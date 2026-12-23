"""Start, configure and test multicast on the existing VMware IP lab."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shlex
import tempfile
import time
import uuid

from scripts.deployment.inventory import REPO_ROOT, load_inventory
from scripts.deployment.render import mac_address, netplan
from scripts.vmware import baseline as vm
from scripts.vmware import management


RUNTIME = REPO_ROOT / ".runtime" / "multicast"
TV_PROGRAM = REPO_ROOT / "scripts" / "multicast" / "tv.py"
ORDER = (*vm.START_ORDER, "TV")
PROFILES = ("TV-R5", "TV-R4", "TV-R6")


def paths():
    result = vm.vm_paths()
    spec = json.loads((vm.LOCAL / "vmware-inventory.json").read_text(encoding="utf-8"))
    tv = Path(spec["devices"]["TV"]["vmx"]).resolve(strict=True)
    if tv.stem != "IPNET-TV" or tv in result.values() or "ubuntu" in map(str.lower, tv.parts):
        raise vm.BaselineError("Unexpected TV VMX")
    result["TV"] = tv
    return result


def router_script(inventory, node):
    interfaces = [i for i in inventory.interfaces_of(node) if i.link_id not in {"MGMT", "L04"}]
    rp = inventory.services["pim_rp_address"]
    group_range = inventory.services["pim_rp_range"]
    commands = ["configure terminal", f"ip pim rp {rp} {group_range}"]
    if inventory.device(node).loopback == rp:
        commands += ["interface lo", "ip pim sm", "exit"]
    for item in interfaces:
        commands += [f"interface {item.name}", "ip pim sm"]
        if item.name == "lan0":
            commands.append("ip igmp")
        commands.append("exit")
    arguments = " ".join("-c " + shlex.quote(command) for command in (*commands, "end", "write memory"))
    return f"""set -eu
test -x /usr/lib/frr/pimd
backup=/var/backups/ipnet-multicast
install -d -m 700 "$backup"
cp -np /etc/frr/daemons /etc/frr/frr.conf "$backup/"
if ! grep -qx 'pimd=yes' /etc/frr/daemons || ! pgrep -x pimd >/dev/null; then
    sed -i 's/^pimd=.*/pimd=yes/' /etc/frr/daemons
    grep -qx 'pimd=yes' /etc/frr/daemons
    systemctl restart frr
fi
vtysh {arguments}
pgrep -x pimd >/dev/null
vtysh -c 'show ip pim rp-info'
"""


def setup(inventory, machines, auth):
    def setup_router(info):
        vm.wait_tools(machines[info.name], auth)
        vm.guest(machines[info.name], auth, router_script(inventory, info.name), root=True)
        print(f"{info.name}: PIM configuration saved", flush=True)

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(setup_router, inventory.routers()))
    for node in (*vm.PCS, "TV"):
        vm.wait_tools(machines[node], auth)
        home = vm.guest(machines[node], auth, 'printf "%s\\n" "$HOME"').strip()
        vm.must("copyFileFromHostToGuest", machines[node], TV_PROGRAM, home + "/ipnet-tv.py", auth=auth)
        print(f"{node}: ~/ipnet-tv.py installed", flush=True)


def set_profile(inventory, tv, auth, profile):
    row = inventory.tv_profiles[profile]
    segment = vm.segment_ids(inventory)[row["intnet"]]
    original = tv.read_text(encoding="utf-8-sig")
    field = r'(?m)^(ethernet1\.pvnID\s*=\s*")[^"\r\n]+(")'
    wired, count = re.subn(field, lambda m: m[1] + segment + m[2], original)
    if count != 1:
        raise vm.BaselineError("TV data NIC has no unique LAN segment")
    running = tv in vm.running_paths()
    if wired != original:
        if running:
            vm.must("stop", tv, "soft", timeout=120)
        if tv in vm.running_paths():
            raise vm.BaselineError("TV must be powered off before changing its LAN segment")
        backup = vm.LOCAL / "tv-before-profile.vmx"
        if not backup.exists():
            backup.write_bytes(tv.read_bytes())
        staged = tv.with_name(tv.name + ".ipnet-profile")
        staged.write_bytes(wired.encode("utf-8"))
        staged.replace(tv)
        running = False
    if not running:
        vm.must("start", tv, "nogui")
    vm.wait_tools(tv, auth)
    config = management.netplan(netplan(inventory, "TV", "ipn-lab"), inventory, "TV", management.host_interface())
    for item in inventory.interfaces_of("TV"):
        config = config.replace(mac_address("ipn-lab", inventory, "TV", item.slot),
                                vm.vm_mac(inventory, "TV", item.slot))
    base = inventory.tv_profiles["TV-R5"]
    config = config.replace(f"{base['ipv4']}/{base['prefix_len']}", f"{row['ipv4']}/{row['prefix_len']}")
    config = config.replace(base["gateway"], row["gateway"])
    body = f"""set -eu
printf '%s' {shlex.quote(config)} > /etc/netplan/50-ipnet.yaml
chmod 600 /etc/netplan/50-ipnet.yaml
netplan generate
netplan apply
    for attempt in $(seq 1 10); do
        if ping -c 2 -W 2 {row['gateway']}; then
            ip -br -4 addr show dev data0
            exit 0
        fi
        sleep 1
    done
    exit 1
"""
    print(f"{profile} ({row['intnet']}): {vm.guest(tv, auth, body, root=True).strip().splitlines()[-1]}", flush=True)


class StreamProcess:
    def __init__(self, path, auth, service, role, address):
        self.path = path
        self.auth = auth
        self.token = "ipnet-tv-" + uuid.uuid4().hex
        self.logfile = f"/tmp/{self.token}.log"
        args = [role, address, "--group", service["mcast_group_tv"],
                "--port", service["mcast_udp_port"], "--ttl", service["mcast_ttl"],
                "--duration", "900", "--run-id", self.token]
        command = (f'exec /usr/bin/python3 "$HOME/ipnet-tv.py" '
                   f'{shlex.join(args)} >{self.logfile} 2>&1')
        vm.must("runProgramInGuest", path, "-noWait", "/bin/sh", "-c", command, auth=auth)

    def read(self):
        with tempfile.TemporaryDirectory(prefix="ipnet-tv-") as temp:
            log = Path(temp) / "log.txt"
            status, message = vm.vmrun("copyFileFromGuestToHost", self.path, self.logfile, log,
                                      auth=self.auth, timeout=30)
            if status and not log.exists():
                if "not found" in message.lower() or "does not exist" in message.lower():
                    return ""
                raise vm.BaselineError(f"Could not read {self.path.stem} stream log: {message}")
            return log.read_text(encoding="utf-8", errors="replace")

    def stop(self):
        pattern = rf"^/usr/bin/python3 .*/ipnet-tv\.py .* --run-id {self.token}$"
        code, message = vm.vmrun("runProgramInGuest", self.path, "/usr/bin/pkill", "-TERM",
                                 "-f", "--", pattern, auth=self.auth, timeout=20)
        if code and "non-zero exit code: 1" not in message:
            print(f"{self.path.stem}: cleanup could not signal the test process", flush=True)
        vm.vmrun("runProgramInGuest", self.path, "/bin/rm", "-f", self.logfile, auth=self.auth, timeout=20)


def retry(label, operation, predicate, timeout=45):
    deadline = time.monotonic() + timeout
    value = None
    while time.monotonic() < deadline:
        value = operation()
        if predicate(value):
            return value
        time.sleep(2)
    raise vm.BaselineError(f"{label}: expected state did not appear\n{value or ''}")


def outgoing_interfaces(table):
    lines = table.strip().splitlines()
    if not lines or "Output" not in lines[0]:
        return set()
    start = lines[0].index("Output")
    end = lines[0].index("TTL", start)
    return {line[start:end].strip() for line in lines[1:]} - {""}


def run_checks(inventory, machines, auth, move_source=False, peering_regression=False):
    report = {"mode": "live", "scenario": "SC-P0", "utc": datetime.now(timezone.utc).isoformat(),
              "status": "ERROR", "checks": {}, "evidence": {}}
    checks = report["checks"]
    evidence = report["evidence"]
    group = inventory.services["mcast_group_tv"]
    rp = inventory.services["pim_rp_address"]
    jobs = []
    receivers = {}
    alternate = inventory.tv_profiles["TV-R5-ALT"]["ipv4"]
    original = inventory.tv_profiles["TV-R5"]["ipv4"]
    changed_profile = False
    added_address = False

    def show(node, command):
        return vm.guest(machines[node], auth, "vtysh -c " + shlex.quote(command), root=True)

    def launch(node, role, address):
        job = StreamProcess(machines[node], auth, inventory.services, role, address)
        jobs.append(job)
        return job

    def receive(node):
        ip = inventory.interface(node, "data0").ipv4
        receivers[node] = launch(node, "receive", ip)

    def packet_lines(log, source):
        return [line for line in log.splitlines() if f"source={source} " in line and "seq=" in line]

    def packets(node, source):
        log = retry(f"{node} receives {source}", receivers[node].read,
                    lambda text: len(packet_lines(text, source)) >= 3, timeout=75)
        return packet_lines(log, source)[-3:]

    def passed(test, note):
        checks[test] = note
        print(f"PASS {test} {note}", flush=True)

    def check_router(node):
        upstream = {"R1": "to-r2", "R2": "to-r4", "R3": "to-r2", "R4": "to-r5",
                    "R6": "to-r5", "R7": "to-r6", "R8": "to-r7", "R9": "to-r7"}
        neighbors = {i.peer_ip for i in inventory.interfaces_of(node)
                     if i.link_id in vm.LIVE_LINKS and inventory.device(i.peer_device).is_router}
        body = ("set -e\nvtysh -c 'show ip pim neighbor'\necho RP-MAPPING\n"
                "vtysh -c 'show ip pim rp-info json'\necho RPF-ROUTES\n"
                f"ip route get {rp}\nip route get {original}\n")

        def ready(output):
            adjacency, rest = output.split("RP-MAPPING\n", 1)
            mapping, routes = rest.split("RPF-ROUTES\n", 1)
            expected = ("dev lo", "dev tv0") if node == "R5" else (f"dev {upstream[node]}",) * 2
            route_lines = [line for line in routes.splitlines() if " dev " in line]
            rp_rows = json.loads(mapping).get(rp, [])
            return (neighbors.issubset(set(adjacency.split()))
                    and any(row.get("group") == inventory.services["pim_rp_range"]
                            and row.get("iAmRP", False) == (node == "R5") for row in rp_rows)
                    and len(route_lines) == 2
                    and all(interface in line for interface, line in zip(expected, route_lines)))

        output = retry(f"{node} PIM, RP and RPF", lambda: vm.guest(machines[node], auth, body, root=True),
                       ready, timeout=70)
        return node, output

    try:
        live = vm.running_paths()
        missing = [n for n, p in machines.items() if p not in live]
        if missing:
            raise vm.BaselineError("Start these project VMs first: " + ", ".join(missing))
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(lambda name: vm.wait_tools(machines[name], auth), ORDER))
        with ThreadPoolExecutor(max_workers=3) as pool:
            evidence["RP, PIM and RPF"] = dict(pool.map(check_router, (d.name for d in inventory.routers())))
        passed("TC-MC-08", "all 9 routers have the expected RP, PIM neighbors and unicast RPF interfaces")
        receive("PC3")
        evidence["R8 membership"] = retry("R8 IGMP membership", lambda: show("R8", "show ip igmp groups"),
                                           lambda output: group in output and "lan0" in output)
        evidence["R8 shared tree"] = show("R8", "show ip pim upstream")
        sender = launch("TV", "send", original)
        evidence["PC3 receiver"] = packets("PC3", original)
        passed("TC-MC-01", "PC3 receives TV stream after joining")
        receive("PC4")
        evidence["PC4 receiver"] = packets("PC4", original)
        evidence["R7 two branches"] = retry("R7 OIL", lambda: show("R7", f"show ip mroute {group}"),
                                            lambda output: all(i in output for i in (original, "to-r6", "to-r8", "to-r9")))
        passed("TC-MC-02", "R7 receives via to-r6 and forwards via to-r8 and to-r9")
        for node in ("PC1", "PC2"):
            receive(node)
        for node in vm.PCS:
            evidence[f"{node} receiver"] = packets(node, original)
        passed("TC-MC-03", "PC1, PC2, PC3 and PC4 all receive from the same sender")
        if peering_regression:
            from scripts.vmware import peering

            evidence["R4 to-r5 qdisc"] = vm.guest(machines["R4"], auth, "tc qdisc show dev to-r5")
            evidence["peering regression"] = {}
            for name in ("SC-P1", "SC-P2", "SC-P0"):
                before = len(packet_lines(receivers["PC3"].read(), original))
                peering.scenario(inventory, machines, auth, name)
                retry(f"PC3 continues in {name}", receivers["PC3"].read,
                      lambda output: len(packet_lines(output, original)) > before)
                evidence["peering regression"][name] = retry(
                    f"R7 uses the Tier 1 multicast tree in {name}", lambda: show("R7", f"show ip mroute {group}"),
                    lambda output: "to-r6" in output and "to-r8" in output and "to-r2" not in output)
                if name in {"SC-P1", "SC-P2"}:
                    evidence[f"connectivity {name}"] = peering.connectivity_matrix(inventory, machines, auth)
                    print(f"PASS TC-E2E-01 {name} all 12 PC pairs", flush=True)
            passed("TC-MC-07", "PC3 continued and the multicast tree stayed on Tier 1 across P1/P2/P0")
        before = len(packet_lines(receivers["PC3"].read(), original))
        receivers["PC4"].stop()
        evidence["R7 after PC4 leave"] = retry("R7 prunes to-r9", lambda: show("R7", f"show ip mroute {group}"),
                                               lambda output: "to-r8" in output and "to-r9" not in output, timeout=65)
        retry("PC3 still receives", receivers["PC3"].read,
              lambda text: len(packet_lines(text, original)) > before)
        passed("TC-MC-04", "PC4 left, R7 pruned to-r9 and PC3 continued receiving")
        sender.stop()
        vm.guest(machines["TV"], auth, f"ip address replace {alternate}/24 dev data0", root=True)
        added_address = True
        sender = launch("TV", "send", alternate)
        evidence["PC3 alternate IP"] = packets("PC3", alternate)
        passed("TC-MC-05A", f"same PC3 socket received from {original} and {alternate}")
        sender.stop()
        if move_source:
            for profile in ("TV-R4", "TV-R6"):
                changed_profile = True
                set_profile(inventory, machines["TV"], auth, profile)
                source = inventory.tv_profiles[profile]["ipv4"]
                sender = launch("TV", "send", source)
                sent = retry(f"{profile} sends", sender.read, lambda log: len(packet_lines(log, source)) >= 3)
                evidence[f"TV sends {profile}"] = packet_lines(sent, source)[-3:]
                try:
                    evidence[f"PC3 {profile}"] = packets("PC3", source)
                finally:
                    for node in (profile.removeprefix("TV-"), "R5", "R8"):
                        evidence[f"{node} mroute {profile}"] = show(node, f"show ip mroute {group}")
                evidence[f"R5 upstream {profile}"] = show("R5", "show ip pim upstream-rpf")
                passed(f"TC-MC-05B {profile}", f"same PC3 socket received from {source}")
                sender.stop()
        if peering_regression:
            for receiver in receivers.values():
                receiver.stop()
            if changed_profile:
                set_profile(inventory, machines["TV"], auth, "TV-R5")
                changed_profile = False
            sender = launch("TV", "send", original)
            sent = retry("TV sends with no receivers", sender.read,
                         lambda log: len(packet_lines(log, original)) >= 3)
            evidence["TV sends after all receivers left"] = packet_lines(sent, original)[-3:]
            evidence["R5 after all receivers left"] = retry(
                "R5 prunes all downstream branches", lambda: show("R5", f"show ip mroute {group}"),
                lambda output: not outgoing_interfaces(output).intersection({"to-r4", "to-r6"}), timeout=90)
            passed("TC-MC-06", "no downstream branch on R5 while TV still transmits")
            sender.stop()
        report["status"] = "PASS"
    except vm.BaselineError as error:
        report["reason"] = str(error)
        raise
    finally:
        for job in reversed(jobs):
            job.stop()
        try:
            if peering_regression:
                from scripts.vmware import peering
                peering.scenario(inventory, machines, auth, "SC-P0")
            if changed_profile:
                set_profile(inventory, machines["TV"], auth, "TV-R5")
            elif added_address:
                vm.guest(machines["TV"], auth,
                         f"ip address del {alternate}/24 dev data0 2>/dev/null || true", root=True)
        except vm.BaselineError:
            report["status"] = "ERROR"
            raise
        finally:
            RUNTIME.mkdir(parents=True, exist_ok=True)
            (RUNTIME / "live-check.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("start")
    actions.add_parser("stop")
    actions.add_parser("setup")
    check = actions.add_parser("check")
    check.add_argument("--move-source", action="store_true")
    check.add_argument("--peering-regression", action="store_true")
    profile = actions.add_parser("profile")
    profile.add_argument("name", choices=PROFILES)
    args = parser.parse_args()
    inventory = load_inventory()
    machines = paths()
    if args.action in {"start", "stop"}:
        live = vm.running_paths()
        order = ORDER if args.action == "start" else reversed(ORDER)
        for node in order:
            instance = machines[node]
            if args.action == "start" and instance not in live:
                vm.must("start", instance, "nogui")
            elif args.action == "stop" and instance in live:
                vm.must("stop", instance, "soft", timeout=150)
            print(f"{node}: {'powered on' if args.action == 'start' else 'powered off'}", flush=True)
    elif args.action == "setup":
        setup(inventory, machines, vm.credentials())
    elif args.action == "profile":
        set_profile(inventory, machines["TV"], vm.credentials(), args.name)
    else:
        run_checks(inventory, machines, vm.credentials(), args.move_source, args.peering_regression)


if __name__ == "__main__":
    try:
        main()
    except vm.BaselineError as error:
        raise SystemExit(str(error)) from None
