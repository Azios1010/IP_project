"""Thin VBoxManage wrapper, ownership state and host resource checks."""
from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
from pathlib import Path

VM_PREFIX = "ipn-"
MIN_DISK_GIB = 8.0
RAM_HEADROOM_GIB = 1.5
OVERHEAD_MIB = 150


class SafetyError(Exception):
    """A safety guard refused the operation (exit code 5)."""


class VBoxError(Exception):
    pass


class VBox:
    def __init__(self, executable: str | None, dry_run: bool = False, log=print):
        self.executable = executable
        self.dry_run = dry_run
        self.log = log

    def _call(self, args: list[str], timeout: float) -> str:
        if not self.executable:
            raise VBoxError("VBoxManage not found; set vboxmanage in .local/config.json")
        done = subprocess.run([self.executable, *args], capture_output=True, text=True,
                              errors="replace", timeout=timeout)
        if done.returncode != 0:
            raise VBoxError(f"VBoxManage {args[0]} failed: {done.stderr.strip()}")
        return done.stdout

    def query(self, args: list[str], timeout: float = 60) -> str:
        """Read-only call."""
        return self._call(args, timeout)

    def change(self, args: list[str], timeout: float = 600) -> str:
        """Call that modifies VirtualBox state; only printed in dry-run."""
        if self.dry_run:
            self.log("DRY-RUN VBoxManage " + subprocess.list2cmdline(args))
            return ""
        return self._call(args, timeout)

    def list_vms(self) -> dict[str, str]:
        """name -> uuid of every registered VM."""
        result = {}
        for line in self.query(["list", "vms"]).splitlines():
            if line.startswith('"'):
                name, _, rest = line[1:].rpartition('" {')
                result[name] = rest.rstrip("}")
        return result

    def info(self, vm: str) -> dict[str, str]:
        result = {}
        for line in self.query(["showvminfo", vm, "--machinereadable"]).splitlines():
            key, separator, value = line.partition("=")
            if separator:
                result[key.strip('"')] = value.strip('"')
        return result


class State:
    """UUIDs of the VMs this project created (.local/state.json)."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.data = {"vms": {}}
        if self.path.is_file():
            self.data = json.loads(self.path.read_text(encoding="utf-8"))

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        os.replace(temporary, self.path)

    def record(self, device: str, uuid: str, **extra) -> None:
        self.data["vms"].setdefault(device, {}).update(uuid=uuid, **extra)
        self.save()

    def get(self, device: str) -> dict:
        return self.data["vms"].get(device, {})

    def forget(self, device: str) -> None:
        self.data["vms"].pop(device, None)
        self.save()


def vm_name(device: str) -> str:
    return VM_PREFIX + device


def require_owned(vbox: VBox, state: State, device: str) -> str:
    """Both the ipn- name and the recorded UUID must match before any modification."""
    name = vm_name(device)
    registered = vbox.list_vms().get(name)
    recorded = state.get(device).get("uuid")
    if registered is None:
        raise SafetyError(f"{name} is not registered")
    if registered != recorded:
        raise SafetyError(f"{name}: UUID is not the one this project created; refusing to touch it")
    return name


def free_ram_gib() -> float | None:
    if os.name != "nt":
        return None

    class MemoryStatus(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong) for n in ("total", "available", "total_page", "available_page",
                                              "total_virtual", "available_virtual", "extended")]

    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return status.available / 2**30


def free_disk_gib(path: str | Path) -> float:
    current = Path(path).resolve()
    while not current.exists() and current != current.parent:
        current = current.parent
    return shutil.disk_usage(current).free / 2**30


def required_ram_gib(vm_count: int, ram_mib: int) -> float:
    return vm_count * (ram_mib + OVERHEAD_MIB) / 1024 + RAM_HEADROOM_GIB


def check_disk(path: str) -> None:
    free = free_disk_gib(path)
    if free < MIN_DISK_GIB:
        raise SafetyError(f"only {free:.1f} GiB free for VMs; {MIN_DISK_GIB:.0f} GiB required")


def check_ram(vm_count: int, ram_mib: int) -> None:
    free = free_ram_gib()
    needed = required_ram_gib(vm_count, ram_mib)
    if free is not None and free < needed:
        raise SafetyError(f"only {free:.1f} GiB RAM free; about {needed:.1f} GiB needed "
                          f"for {vm_count} more VM(s)")
