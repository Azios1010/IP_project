"""A09: stages 2-6 of docs/architecture/08_MANAGEMENT_NETWORK.md, one VM at a time."""
from __future__ import annotations

import re
import subprocess
import time

from scripts.virtualbox import provision
from scripts.virtualbox.vbox import State, VBox, VBoxError, require_owned

from .executor import SshExecutor
from .inventory import Inventory
from .render import (BOOTSTRAP_PATH, MGMT_DHCP, MGMT_STATIC, NETPLAN_PATH, NFT_PATH, firewall,
                     mac_address, netplan)
from .settings import Settings

LEASE_PATTERN = re.compile(r"IP Address:\s*(\d+\.\d+\.\d+\.\d+)")


class BootstrapError(Exception):
    pass


def parse_lease(text: str) -> str | None:
    match = LEASE_PATTERN.search(text)
    return match.group(1) if match else None


def ssh_executor(settings: Settings, hosts: dict[str, str], accept_new: bool = False) -> SshExecutor:
    return SshExecutor(hosts, settings.ssh_user, settings.key_path(), settings.known_hosts,
                       accept_new_host_keys=accept_new)


def wait_until(check, timeout: float, interval: float = 3, sleep=time.sleep):
    deadline = time.monotonic() + timeout
    while True:
        value = check()
        if value:
            return value
        if time.monotonic() >= deadline:
            return None
        sleep(interval)


class Bootstrapper:
    def __init__(self, vbox: VBox, state: State, inv: Inventory, settings: Settings,
                 executor_factory=ssh_executor, timeout: float = 180, log=print):
        self.vbox, self.state, self.inv, self.settings = vbox, state, inv, settings
        self.executor_factory = executor_factory
        self.timeout = timeout
        self.log = log

    def plan(self, device: str) -> list[str]:
        static = self.inv.device(device).mgmt_ip
        return [f"{device} stage 2: start with only NIC 1 cabled",
                f"{device} stage 3: find DHCP lease by MAC",
                f"{device} stage 4: trust host key, verify MAC addresses",
                f"{device} stage 5: hostname, netplan DHCP + {static}, reboot",
                f"{device} stage 6: static only, mgmt firewall, connect data cables"]

    def _must(self, executor, device, argv, input_text=None):
        result = executor.run(device, argv, timeout=60, input_text=input_text)
        if not result.ok:
            raise BootstrapError(f"{device}: {' '.join(argv)}: {result.stderr.strip()}")
        return result

    def _lease(self, device: str) -> str | None:
        mac = mac_address(self.settings.lab_id, self.inv, device, 1).replace(":", "").upper()
        try:
            output = self.vbox.query(["dhcpserver", "findlease",
                                      f"--interface={self.settings.hostonly_adapter}",
                                      f"--mac-address={mac}"])
        except VBoxError:
            return None          # no lease yet
        return parse_lease(output)

    def _ready(self, executor, device) -> bool:
        return executor.run(device, ["true"], timeout=20).ok

    def _forget_host_key(self, device: str) -> None:
        # A recreated clone has a new host key; drop only this project's old entry.
        subprocess.run(["ssh-keygen", "-R", f"ipn-{device}", "-f", self.settings.known_hosts],
                       capture_output=True, check=False)

    def run(self, device: str) -> None:
        name = require_owned(self.vbox, self.state, device)
        if self.state.get(device).get("bootstrapped"):
            self.log(f"{device}: already bootstrapped")
            return
        static = self.inv.device(device).mgmt_ip
        if not provision.is_running(self.vbox, device):
            self.vbox.change(["startvm", name, "--type", "headless"])

        address = wait_until(lambda: self._lease(device), self.timeout)
        if not address:
            raise BootstrapError(f"{device}: no DHCP lease; check the host-only DHCP server or use console")
        self._forget_host_key(device)
        first = self.executor_factory(self.settings, {device: address}, accept_new=True)
        if not wait_until(lambda: self._ready(first, device), self.timeout):
            raise BootstrapError(f"{device}: SSH with key failed at {address}")

        links = self._must(first, device, ["ip", "-br", "link"]).stdout.lower()
        for item in self.inv.interfaces_of(device):
            mac = mac_address(self.settings.lab_id, self.inv, device, item.slot)
            if mac not in links:
                raise BootstrapError(f"{device}: guest lacks NIC {item.slot} ({item.name}); wrong VM "
                                     "or adapter not supported")

        self._must(first, device, ["sudo", "hostnamectl", "set-hostname", device])
        self._must(first, device, ["sudo", "tee", NETPLAN_PATH],
                   netplan(self.inv, device, self.settings.lab_id, MGMT_DHCP))
        self._must(first, device, ["sudo", "rm", "-f", BOOTSTRAP_PATH])
        first.run(device, ["sudo", "reboot"], timeout=20)   # connection drops; result ignored

        final = self.executor_factory(self.settings, {device: static}, accept_new=False)
        time.sleep(10)
        if not wait_until(lambda: self._ready(final, device), self.timeout):
            raise BootstrapError(f"{device}: {static} unreachable after reboot; recover from console")
        self._must(final, device, ["sudo", "tee", NETPLAN_PATH],
                   netplan(self.inv, device, self.settings.lab_id, MGMT_STATIC))
        self._must(final, device, ["sudo", "netplan", "apply"])
        self._must(final, device, ["sudo", "tee", NFT_PATH], firewall())
        self._must(final, device, ["sudo", "nft", "-f", NFT_PATH])
        self._must(final, device, ["sudo", "systemctl", "enable", "nftables"])
        if not wait_until(lambda: self._ready(final, device), 60):
            raise BootstrapError(f"{device}: lost SSH after enabling the firewall; recover from console")
        provision.connect_data_cables(self.vbox, self.state, self.inv, device)
        self.state.record(device, self.state.get(device)["uuid"], bootstrapped=True)
        self.log(f"{device}: bootstrapped")
