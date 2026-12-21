"""Static unit tests (no VM): inventory, validator, SSH executor, guest files."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.deployment import render
from scripts.deployment.executor import SshExecutor
from scripts.deployment.inventory import TOPOLOGY_DIR, InventoryError, load_inventory
from scripts.deployment.validate import validate

INV = load_inventory()


def broken_copy(file, old, new):
    folder = Path(tempfile.mkdtemp())
    shutil.copytree(TOPOLOGY_DIR, folder, dirs_exist_ok=True)
    text = (folder / file).read_text(encoding="utf-8")
    assert old in text, old
    (folder / file).write_text(text.replace(old, new, 1), encoding="utf-8")
    return folder


class InventoryTests(unittest.TestCase):
    def test_loads_every_csv(self):
        self.assertEqual(len(INV.devices), 14)
        self.assertEqual(len(INV.routers()), 9)
        self.assertEqual(len(INV.links), 16)
        self.assertEqual(INV.interface("R2", "to-r7").slot, 5)
        self.assertTrue(INV.scenarios and INV.tv_profiles and INV.qos_classes and INV.services)

    def test_missing_column_is_an_error(self):
        folder = broken_copy("devices.csv", "mgmt_ip", "management")
        with self.assertRaises(InventoryError):
            load_inventory(folder)


class ValidatorTests(unittest.TestCase):
    def test_repository_topology_is_valid(self):
        self.assertEqual(validate(INV), [])

    def test_catches_deliberate_mistakes(self):
        for file, old, new, expected in (
                ("addressing.csv", "10.1.12.2,30", "10.1.12.1,30", "duplicate IP"),
                ("interfaces.csv", "ipn-L01", "ipn-L99", "intnet"),
                ("interfaces.csv", "R1,3,lan0", "R1,4,lan0", "NIC slots"),
                ("links.csv", "10.1.23.0/30", "10.1.99.0/30", "not in"),
                ("services.csv", "10.2.255.5", "10.2.255.99", "pim_rp_address")):
            with self.subTest(file=file, new=new):
                errors = validate(load_inventory(broken_copy(file, old, new)))
                self.assertTrue(any(expected in e for e in errors), errors)


class ExecutorTests(unittest.TestCase):
    """A Python script stands in for the ssh program."""

    def make(self, body):
        script = Path(tempfile.mkdtemp()) / "fake_ssh.py"
        script.write_text("import sys, time\n" + body, encoding="utf-8")
        return SshExecutor({"R1": "192.0.2.1"}, "ipnet", "key", "known hosts",
                           ssh_command=[sys.executable, str(script)])

    def test_arguments_are_quoted_and_host_keys_checked(self):
        command = self.make("").build_command("R1", ["vtysh", "-c", "show ip route; reboot"])
        self.assertEqual(command[-1], "vtysh -c 'show ip route; reboot'")
        self.assertIn("StrictHostKeyChecking=yes", command)
        self.assertIn("BatchMode=yes", command)

    def test_returns_output_and_passes_input(self):
        result = self.make("print(sys.stdin.read().upper(), end='')").run("R1", ["cat"], input_text="abc")
        self.assertTrue(result.ok)
        self.assertEqual(result.stdout, "ABC")

    def test_timeout(self):
        result = self.make("time.sleep(20)").run("R1", ["true"], timeout=1)
        self.assertTrue(result.timed_out)
        self.assertFalse(result.ok)

    def test_unknown_device(self):
        with self.assertRaises(KeyError):
            self.make("").run("R9", ["true"])


class GuestFileTests(unittest.TestCase):
    def test_mac_addresses_are_unique_and_local(self):
        macs = [render.mac_address("lab", INV, i.device, i.slot) for i in INV.interfaces]
        self.assertEqual(len(macs), len(set(macs)))
        self.assertTrue(all(m.startswith("02:") for m in macs))

    def test_netplan_stages(self):
        def load(stage, device="PC1"):
            return json.loads(render.netplan(INV, device, "lab", stage))["network"]["ethernets"]

        first = load(render.MGMT_DHCP)
        self.assertTrue(first["mgmt0"]["dhcp4"])
        self.assertNotIn("addresses", first["data0"])
        self.assertFalse(load(render.MGMT_STATIC)["mgmt0"]["dhcp4"])
        full = load(render.FULL)
        self.assertEqual(full["data0"]["routes"], [{"to": "0.0.0.0/0", "via": "10.1.1.1"}])
        self.assertNotIn("routes", full["mgmt0"])

    def test_sysctl_and_firewall(self):
        self.assertIn("ip_forward = 1", render.sysctl(INV, "R1"))
        self.assertIn("ip_forward = 0", render.sysctl(INV, "PC1"))
        rules = render.firewall()
        self.assertIn("ip saddr 192.168.56.1 tcp dport 22 accept", rules)
        self.assertNotIn("$HOST_IP", rules)


if __name__ == "__main__":
    unittest.main()
