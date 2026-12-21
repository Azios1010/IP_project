"""A08: linked clones with deterministic MACs; start and stop in the documented order."""
from __future__ import annotations

import time

from scripts.deployment.inventory import Inventory
from scripts.deployment.render import mac_address
from scripts.deployment.settings import Settings

from .vbox import SafetyError, State, VBox, VBoxError, check_disk, check_ram, require_owned, vm_name

MAX_NICS = 8
START_ORDER = [["R5", "R4", "R6"], ["R2", "R7"], ["R1", "R3", "R8"], ["R9", "TV"],
               ["PC1", "PC2", "PC3"], ["PC4"]]
STOP_ORDER = [["PC1", "PC2", "PC3", "PC4", "TV"], ["R1", "R3", "R8", "R9"], ["R2", "R7"],
              ["R4", "R6", "R5"]]


def profile_devices(inv: Inventory, profile: str) -> tuple[list[str], int, int]:
    row = inv.profiles[profile]
    return row["devices"].split(), int(row["ram_mib_per_vm"]), int(row["vcpu_per_vm"])


def nic_arguments(inv: Inventory, settings: Settings, device: str, cables_on: bool) -> list[str]:
    """Only mgmt0 (slot 1) is cabled at first; data cables are connected after bootstrap."""
    used = {i.slot: i for i in inv.interfaces_of(device)}
    args: list[str] = []
    for slot in range(1, MAX_NICS + 1):
        item = used.get(slot)
        if item is None:
            args += [f"--nic{slot}", "none"]
            continue
        mac = mac_address(settings.lab_id, inv, device, slot).replace(":", "").upper()
        if item.mode == "hostonly":
            args += [f"--nic{slot}", "hostonly", f"--hostonlyadapter{slot}", settings.hostonly_adapter]
        else:
            args += [f"--nic{slot}", "intnet", f"--intnet{slot}", item.intnet]
        args += [f"--nictype{slot}", settings.nic_type, f"--macaddress{slot}", mac,
                 f"--cableconnected{slot}", "on" if slot == 1 or cables_on else "off"]
    return args


def differences(inv: Inventory, settings: Settings, device: str, info: dict) -> list[str]:
    """Compare showvminfo output with interfaces.csv (TC-TOP-02). Cables are not compared."""
    problems = []
    used = {i.slot: i for i in inv.interfaces_of(device)}
    for slot in range(1, MAX_NICS + 1):
        item = used.get(slot)
        kind = info.get(f"nic{slot}", "none")
        if item is None:
            if kind != "none":
                problems.append(f"slot {slot}: unexpected {kind}")
            continue
        if kind != item.mode:
            problems.append(f"slot {slot}: {kind}, expected {item.mode}")
        if item.mode == "intnet" and info.get(f"intnet{slot}") != item.intnet:
            problems.append(f"slot {slot}: intnet {info.get(f'intnet{slot}')}, expected {item.intnet}")
        mac = mac_address(settings.lab_id, inv, device, slot).replace(":", "").upper()
        if info.get(f"macaddress{slot}") != mac:
            problems.append(f"slot {slot}: MAC mismatch")
    return problems


def mac_conflicts(vbox: VBox, inv: Inventory, settings: Settings, devices: list[str]) -> list[str]:
    wanted = {mac_address(settings.lab_id, inv, d, i.slot).replace(":", "").upper(): d
              for d in devices for i in inv.interfaces_of(d)}
    ours = {vm_name(d) for d in inv.devices}
    problems = []
    for name in vbox.list_vms():
        if name in ours:
            continue
        for key, value in vbox.info(name).items():
            if key.startswith("macaddress") and value in wanted:
                problems.append(f"MAC for {wanted[value]} already used by VM {name}")
    return problems


def clone_arguments(settings: Settings, device: str) -> list[str]:
    args = ["clonevm", settings.golden_vm, "--snapshot", settings.golden_snapshot,
            "--options", "link", "--name", vm_name(device), "--register"]
    if settings.vm_dir:
        args += ["--basefolder", settings.vm_dir]
    return args


def provision(vbox: VBox, state: State, inv: Inventory, settings: Settings, profile: str,
              only: list[str] | None = None, log=print) -> list[str]:
    """Create missing VMs. Existing correct VMs are skipped; on failure only new VMs are removed."""
    devices, ram, cpus = profile_devices(inv, profile)
    if only:
        unknown = set(only) - set(inv.devices)
        if unknown:
            raise SafetyError(f"unknown device(s) {sorted(unknown)}")
        devices = only
    if not settings.vm_dir and not vbox.dry_run:
        raise SafetyError("set vm_dir in .local/config.json so clones do not land on the system drive")

    existing: dict[str, str] = {}
    if not vbox.dry_run:
        check_disk(settings.vm_dir)
        existing = vbox.list_vms()
        if settings.golden_vm not in existing:
            raise SafetyError(f"golden VM {settings.golden_vm} is not registered")
        conflicts = mac_conflicts(vbox, inv, settings, devices)
        if conflicts:
            raise SafetyError("; ".join(conflicts))

    created: list[str] = []
    try:
        for device in devices:
            name = vm_name(device)
            if name in existing:
                require_owned(vbox, state, device)
                problems = differences(inv, settings, device, vbox.info(name))
                if problems:
                    raise SafetyError(f"{name} exists but differs: {'; '.join(problems)}")
                log(f"{name}: already provisioned")
                continue
            vbox.change(clone_arguments(settings, device))
            if not vbox.dry_run:
                state.record(device, vbox.list_vms()[name], bootstrapped=False)
            created.append(device)
            vbox.change(["modifyvm", name, "--memory", str(ram), "--cpus", str(cpus),
                         *nic_arguments(inv, settings, device, cables_on=False)])
    except (VBoxError, SafetyError):
        for device in reversed(created):
            if vbox.dry_run:
                continue
            name = require_owned(vbox, state, device)
            log(f"rollback: removing {name} created in this run")
            vbox.change(["unregistervm", name, "--delete"])
            state.forget(device)
        raise
    return created


def is_running(vbox: VBox, device: str) -> bool:
    return vbox.info(vm_name(device)).get("VMState") == "running"


def set_link(vbox: VBox, state: State, device: str, slot: int, value: str) -> None:
    if vbox.dry_run:
        vbox.change(["controlvm", vm_name(device), f"setlinkstate{slot}", value])
        return
    name = require_owned(vbox, state, device)
    vbox.change(["controlvm", name, f"setlinkstate{slot}", value])


def connect_data_cables(vbox: VBox, state: State, inv: Inventory, device: str) -> None:
    for item in inv.interfaces_of(device):
        if item.slot > 1:
            set_link(vbox, state, device, item.slot, "on")


def start(vbox: VBox, state: State, inv: Inventory, profile: str, wait_ready=None,
          only: list[str] | None = None, log=print) -> None:
    """Headless start in batches of at most 3, waiting for SSH between batches."""
    devices, ram, _ = profile_devices(inv, profile)
    if only:
        devices = only
    for batch in START_ORDER:
        pending = [d for d in batch if d in devices]
        if not vbox.dry_run:
            pending = [d for d in pending if not is_running(vbox, d)]
        if not pending:
            continue
        if not vbox.dry_run:
            check_ram(len(pending), ram)
        for device in pending:
            name = vm_name(device) if vbox.dry_run else require_owned(vbox, state, device)
            vbox.change(["startvm", name, "--type", "headless"])
        if vbox.dry_run:
            continue
        for device in pending:
            if state.get(device).get("bootstrapped"):
                connect_data_cables(vbox, state, inv, device)
                if wait_ready and not wait_ready(device):
                    raise VBoxError(f"{device}: SSH not ready; stopping before the next batch")
        log("started " + " ".join(pending))


def stop(vbox: VBox, state: State, inv: Inventory, profile: str, timeout: float = 90,
         log=print, sleep=time.sleep) -> list[str]:
    """ACPI shutdown; never force power off. Returns the devices still running."""
    devices, _, _ = profile_devices(inv, profile)
    stubborn: list[str] = []
    for batch in STOP_ORDER:
        waiting = []
        for device in batch:
            if device not in devices:
                continue
            if vbox.dry_run:
                vbox.change(["controlvm", vm_name(device), "acpipowerbutton"])
            elif vm_name(device) in vbox.list_vms() and is_running(vbox, device):
                vbox.change(["controlvm", require_owned(vbox, state, device), "acpipowerbutton"])
                waiting.append(device)
        deadline = time.monotonic() + timeout
        while waiting and time.monotonic() < deadline:
            sleep(3)
            waiting = [d for d in waiting if is_running(vbox, d)]
        stubborn += waiting
    if stubborn:
        log("still running (not forced): " + " ".join(stubborn))
    return stubborn
