"""A12/A19: push files to a guest: compare, back up, write, apply, verify, restore on failure."""
from __future__ import annotations

from dataclasses import dataclass, field

from .executor import Executor
from .render import DAEMONS_PATH, NETPLAN_PATH, NFT_PATH, SYSCTL_PATH

FRR_CONF = "/etc/frr/frr.conf"
BACKUP_SUFFIX = ".ipnet-bak"   # netplan ignores files that do not end in .yaml


class DeployError(Exception):
    pass


@dataclass
class Change:
    device: str
    changed: list = field(default_factory=list)
    unchanged: list = field(default_factory=list)
    applied: bool = False


def apply_commands(paths: list[str]) -> list[list[str]]:
    commands = []
    if SYSCTL_PATH in paths:
        commands.append(["sudo", "sysctl", "--system"])
    if NETPLAN_PATH in paths:
        commands.append(["sudo", "netplan", "apply"])
    if NFT_PATH in paths:
        commands += [["sudo", "nft", "-f", NFT_PATH], ["sudo", "systemctl", "enable", "nftables"]]
    if DAEMONS_PATH in paths or FRR_CONF in paths:
        commands += [["sudo", "systemctl", "enable", "frr"], ["sudo", "systemctl", "restart", "frr"],
                     ["sudo", "systemctl", "is-active", "frr"]]
    return commands


class Deployer:
    def __init__(self, executor: Executor, timeout: float = 60):
        self.executor = executor
        self.timeout = timeout

    def _run(self, device, argv, input_text=None, check=True):
        result = self.executor.run(device, argv, timeout=self.timeout, input_text=input_text)
        if check and not result.ok:
            raise DeployError(f"{device}: {' '.join(argv)} failed: "
                              f"{result.stderr.strip() or result.stdout.strip()}")
        return result

    def _write(self, device, path, content):
        self._run(device, ["sudo", "tee", path], input_text=content)

    def apply(self, device: str, files: dict[str, str], dry_run: bool = False) -> Change:
        change = Change(device)
        old: dict[str, str | None] = {}
        for path, content in files.items():
            current = self._run(device, ["sudo", "cat", path], check=False)
            if current.returncode == 255 or current.timed_out:
                raise DeployError(f"{device}: unreachable: {current.stderr.strip()}")
            if current.ok and current.stdout.replace("\r\n", "\n") == content:
                change.unchanged.append(path)
            else:
                old[path] = current.stdout if current.ok else None
                change.changed.append(path)
        if dry_run or not change.changed:
            return change

        if FRR_CONF in change.changed:          # syntax check before touching anything
            staged = "/tmp/ipnet-frr.conf"
            self._write(device, staged, files[FRR_CONF])
            self._run(device, ["sudo", "vtysh", "-C", "-f", staged])

        try:
            for path in change.changed:
                if old[path] is not None:
                    self._run(device, ["sudo", "cp", "-p", path, path + BACKUP_SUFFIX])
                self._write(device, path, files[path])
            for argv in apply_commands(change.changed):
                self._run(device, argv)
        except DeployError as exc:
            failures = self._restore(device, change.changed, old)
            suffix = f"; restore also failed: {failures}" if failures else "; previous files restored"
            raise DeployError(f"{exc}{suffix}") from None
        change.applied = True
        return change

    def _restore(self, device, paths, old) -> list[str]:
        failures = []
        for path in paths:
            argv = (["sudo", "rm", "-f", path] if old[path] is None
                    else ["sudo", "cp", "-p", path + BACKUP_SUFFIX, path])
            if not self.executor.run(device, argv, timeout=self.timeout).ok:
                failures.append(path)
        for argv in apply_commands(paths):
            if not self.executor.run(device, argv, timeout=self.timeout).ok:
                failures.append(" ".join(argv))
        return failures
