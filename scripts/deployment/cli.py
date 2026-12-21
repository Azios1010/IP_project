"""`ipnet` command line.  Run from the repository root:  python -m scripts.deployment.cli <command>

Exit codes (SHARED_CONTRACT section 4): 0 ok, 1 check failed, 2 usage, 3 blocked, 4 error, 5 refused.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from scripts.routing.frr import BASELINE_SCENARIO, routing_fragments
from scripts.routing.scenario import ScenarioController, ScenarioError
from scripts.virtualbox import provision
from scripts.virtualbox.vbox import (SafetyError, State, VBox, VBoxError, free_disk_gib,
                                     free_ram_gib, MIN_DISK_GIB, required_ram_gib, vm_name)

from . import assembler, render
from .bootstrap import BootstrapError, Bootstrapper, ssh_executor, wait_until
from .deployer import Deployer, DeployError
from .fragments import FragmentError, load_directory
from .inventory import REPO_ROOT, InventoryError, load_inventory
from .settings import SettingsError, load_settings
from .validate import validate

OK, FAIL, USAGE, BLOCKED, ERROR, REFUSED = 0, 1, 2, 3, 4, 5
RENDER_DIR = REPO_ROOT / ".runtime" / "rendered"


class Context:
    def __init__(self, args):
        self.args = args
        self.inv = load_inventory()
        self.settings = load_settings()
        self.state = State(self.settings.state_file)
        self.vbox = VBox(self.settings.find_vboxmanage(), dry_run=getattr(args, "dry_run", False))

    def devices(self) -> list[str]:
        if getattr(self.args, "device", None):
            for name in self.args.device:
                self.inv.device(name)
            return self.args.device
        return self.inv.profiles[self.args.profile]["devices"].split()

    def executor(self):
        hosts = {name: d.mgmt_ip for name, d in self.inv.devices.items()}
        return ssh_executor(self.settings, hosts)

    def fragments(self, scenario=BASELINE_SCENARIO):
        result = routing_fragments(self.inv, scenario)
        if getattr(self.args, "fragments", None):
            result += load_directory(self.args.fragments)
        return result


def cmd_validate(ctx) -> int:
    errors = validate(ctx.inv)
    if not errors:
        for name in ctx.inv.devices:
            render.device_files(ctx.inv, name, ctx.settings.lab_id, ctx.fragments())
    for error in errors:
        print("ERROR " + error)
    print(f"{len(errors)} problem(s)")
    return FAIL if errors else OK


def cmd_render(ctx) -> int:
    fragments = ctx.fragments(ctx.args.scenario)
    for name in ctx.devices():
        folder = RENDER_DIR / name
        folder.mkdir(parents=True, exist_ok=True)
        for path, content in render.device_files(ctx.inv, name, ctx.settings.lab_id, fragments).items():
            target = folder / Path(path).name
            target.write_text(content, encoding="utf-8", newline="\n")
        print(f"rendered {folder.relative_to(REPO_ROOT).as_posix()}")
    return OK


def cmd_doctor(ctx) -> int:
    checks = []
    exe = ctx.settings.find_vboxmanage()
    checks.append(("VBoxManage", bool(exe), exe or "not found"))
    if exe:
        version = ctx.vbox.query(["--version"]).strip()
        checks.append(("VirtualBox 7.2.x", version.startswith("7.2"), version))
        adapters = ctx.vbox.query(["list", "hostonlyifs"])
        checks.append(("host-only adapter", ctx.settings.hostonly_adapter in adapters,
                       ctx.settings.hostonly_adapter))
        dhcp = ctx.vbox.query(["list", "dhcpservers"])
        enabled = any(ctx.settings.hostonly_adapter in block and
                      any(line.split(":", 1)[-1].strip() == "Yes" for line in block.splitlines()
                          if line.strip().startswith("Enabled"))
                      for block in dhcp.split("NetworkName:"))
        checks.append(("host-only DHCP server enabled", enabled, "needed only for bootstrap"))
        checks.append(("golden VM", ctx.settings.golden_vm in ctx.vbox.list_vms(), ctx.settings.golden_vm))
    checks.append(("vm_dir set", bool(ctx.settings.vm_dir), ctx.settings.vm_dir or "missing"))
    if ctx.settings.vm_dir:
        free = free_disk_gib(ctx.settings.vm_dir)
        checks.append(("disk", free >= MIN_DISK_GIB, f"{free:.1f} GiB free, need {MIN_DISK_GIB:.0f}"))
    checks.append(("SSH private key", Path(ctx.settings.key_path()).is_file(), ctx.settings.ssh_key))
    devices, ram, _ = provision.profile_devices(ctx.inv, ctx.args.profile)
    free = free_ram_gib()
    needed = required_ram_gib(len(devices), ram)
    checks.append((f"RAM for profile {ctx.args.profile}", free is None or free >= needed,
                   f"{free:.1f} GiB free, need {needed:.1f}" if free else "unknown"))
    for label, passed, detail in checks:
        print(f"{'PASS' if passed else 'FAIL'}  {label}: {detail}")
    return OK if all(c[1] for c in checks) else FAIL


def cmd_provision(ctx) -> int:
    provision.provision(ctx.vbox, ctx.state, ctx.inv, ctx.settings, ctx.args.profile, ctx.args.device)
    return OK


def cmd_start(ctx) -> int:
    executor = ctx.executor()

    def ready(device):
        return wait_until(lambda: executor.run(device, ["true"], timeout=20).ok, 180)

    provision.start(ctx.vbox, ctx.state, ctx.inv, ctx.args.profile, ready, ctx.args.device)
    return OK


def cmd_stop(ctx) -> int:
    return ERROR if provision.stop(ctx.vbox, ctx.state, ctx.inv, ctx.args.profile) else OK


def cmd_bootstrap(ctx) -> int:
    worker = Bootstrapper(ctx.vbox, ctx.state, ctx.inv, ctx.settings)
    for device in ctx.devices():
        if ctx.args.dry_run:
            print("\n".join(worker.plan(device)))
        else:
            worker.run(device)
    return OK


def cmd_deploy(ctx) -> int:
    errors = validate(ctx.inv)
    if errors:
        print("\n".join("ERROR " + e for e in errors))
        return FAIL
    fragments = ctx.fragments()
    # Assemble everything first so a conflict stops the run before any guest is touched.
    files = {d: render.device_files(ctx.inv, d, ctx.settings.lab_id, fragments) for d in ctx.devices()}
    if ctx.args.dry_run:
        for device, items in files.items():
            print(f"DRY-RUN {device}: would compare and write {', '.join(items)}")
        return OK
    deployer = Deployer(ctx.executor())
    for device, items in files.items():
        change = deployer.apply(device, items)
        print(f"{device}: changed {change.changed or 'nothing'}")
    return OK


def cmd_status(ctx) -> int:
    registered = ctx.vbox.list_vms()
    executor = ctx.executor()
    bad = 0
    for name in ctx.devices():
        vm = vm_name(name)
        vm_state = ctx.vbox.info(vm).get("VMState", "?") if vm in registered else "absent"
        ssh = "-"
        neighbors = ""
        if vm_state == "running":
            ssh = "ok" if executor.run(name, ["true"], timeout=15).ok else "unreachable"
            info = ctx.inv.device(name)
            if ssh == "ok" and info.is_router:
                commands = []
                if info.igp == "OSPF":
                    commands.append("show ip ospf neighbor")
                if info.igp == "RIPv2":
                    commands.append("show ip rip status")
                if info.bgp_role != "-":
                    commands.append("show bgp ipv4 unicast summary")
                for command in commands:
                    neighbors += f"\n--- {command}\n" + executor.run(
                        name, ["sudo", "vtysh", "-c", command]).stdout.rstrip()
        bad += vm_state != "running" or ssh != "ok"
        print(f"{name:4} vm={vm_state} ssh={ssh}{neighbors}")
    return FAIL if bad else OK


def cmd_scenario(ctx) -> int:
    scenario_id = ctx.args.scenario_id
    row = ctx.inv.scenarios.get(scenario_id)
    if row is None:
        print(f"unknown scenario {scenario_id}")
        return USAGE
    if row["group"] != "peering":
        print(f"{scenario_id} belongs to the {row['group']} module (Member B), not implemented yet")
        return BLOCKED

    def set_cable(device, slot, value):
        provision.set_link(ctx.vbox, ctx.state, device, slot, value)

    controller = ScenarioController(ctx.inv, ctx.executor(), set_cable)
    result = controller.apply(scenario_id, dry_run=ctx.args.dry_run)
    if ctx.args.dry_run:
        for router, argv in result.vtysh.items():
            print(f"DRY-RUN {router}: {subprocess.list2cmdline(argv)}")
        for router, slot, value in result.cables:
            print(f"DRY-RUN cable {router} NIC {slot} -> {value}")
    else:
        print(f"applied {scenario_id}")
    return OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ipnet", description="IP network lab (Member A commands)")
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name, func, profile=False, device=False, dry_run=False, fragments=False):
        sub = commands.add_parser(name)
        sub.set_defaults(func=func)
        if profile:
            sub.add_argument("--profile", default="full", choices=["igp", "bgp", "multicast", "full"])
        if device:
            sub.add_argument("--device", action="append", help="limit to this device (repeatable)")
        if dry_run:
            sub.add_argument("--dry-run", action="store_true")
        if fragments:
            sub.add_argument("--fragments", help="directory of extra fragment JSON files (Member B)")
        return sub

    add("validate", cmd_validate, fragments=True)
    add("render", cmd_render, profile=True, device=True, fragments=True).add_argument(
        "--scenario", default=BASELINE_SCENARIO)
    add("doctor", cmd_doctor, profile=True)
    add("provision", cmd_provision, profile=True, device=True, dry_run=True)
    add("start", cmd_start, profile=True, device=True, dry_run=True)
    add("stop", cmd_stop, profile=True, dry_run=True)
    add("bootstrap", cmd_bootstrap, profile=True, device=True, dry_run=True)
    add("deploy", cmd_deploy, profile=True, device=True, dry_run=True, fragments=True)
    add("status", cmd_status, profile=True, device=True)
    add("scenario", cmd_scenario, dry_run=True).add_argument("scenario_id")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(Context(args))
    except SafetyError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return REFUSED
    except (InventoryError, SettingsError, FragmentError, DeployError, BootstrapError,
            ScenarioError, VBoxError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return ERROR


if __name__ == "__main__":
    sys.exit(main())
