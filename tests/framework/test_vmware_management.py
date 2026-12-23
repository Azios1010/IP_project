"""Offline checks for the single management NIC, independent of any local VM."""

import ipaddress
import json
import unittest

from scripts.deployment import render
from scripts.deployment.inventory import load_inventory
from scripts.vmware import baseline, hostssh, management


class ManagementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inv = load_inventory()
        cls.host = ipaddress.ip_interface("192.168.30.1/24")

    def test_address_and_netplan_preserve_data_plane(self):
        expected = {f"R{i}": 10 + i for i in range(1, 10)}
        expected.update({f"PC{i}": 20 + i for i in range(1, 5)})
        expected["TV"] = 31
        self.assertEqual(set(expected), set(self.inv.devices))
        for node, suffix in expected.items():
            with self.subTest(node=node):
                original = render.netplan(self.inv, node, "ipn-lab")
                new = management.netplan(original, self.inv, node, self.host)
                desired = json.loads(original)
                mgmt = desired["network"]["ethernets"]["mgmt0"]
                mgmt["addresses"] = [f"192.168.30.{suffix}/24"]
                self.assertNotIn("routes", mgmt)
                self.assertEqual(json.loads(new), desired)
                self.assertEqual(management.netplan(new, self.inv, node, self.host), new)

    def test_migrate_and_rewire(self):
        for node in self.inv.devices:
            with self.subTest(node=node):
                segments = baseline.segment_ids(self.inv)
                fresh = baseline.wire_guest("", self.inv, node, segments)
                self.assertEqual(fresh.count('vnet = "VMnet1"'), 1)
                self.assertEqual(fresh.count('.address = "'), len(self.inv.interfaces_of(node)))
                legacy = fresh.replace('ethernet0.connectionType = "custom"', 'ethernet0.connectionType = "pvn"')
                legacy = legacy.replace('ethernet0.vnet = "VMnet1"',
                                        f'ethernet0.pvnID = "{baseline.segment_id("ipn-MGMT")}"')
                last = max(i.slot for i in self.inv.interfaces_of(node))
                lines = management.hostonly_nic(f"ethernet{last}", baseline.vm_mac(self.inv, node, last + 1))
                legacy += "\n".join(lines).replace("e1000", "vmxnet3") + "\n"
                migrated, _ = hostssh.vmx_with_hostonly(legacy, self.inv, node)
                self.assertEqual(migrated, fresh)
                self.assertEqual(hostssh.vmx_with_hostonly(migrated, self.inv, node)[0], fresh)
                self.assertEqual(baseline.wire_guest(legacy, self.inv, node, segments), fresh)
                with self.assertRaises(ValueError):
                    hostssh.vmx_with_hostonly(legacy.replace("VMnet1", "VMnet8"), self.inv, node)
                with self.assertRaises(baseline.BaselineError):
                    hostssh.vmx_with_hostonly(legacy + 'checkpoint.vmState = "guest.vmss"', self.inv, node)

    def test_firewall_and_custom_subnet(self):
        host = ipaddress.ip_interface("192.168.77.2/24")
        self.assertEqual(str(management.address(self.inv, "TV", host)), "192.168.77.31")
        rules = management.firewall(host)
        self.assertIn('iifname "mgmt0" ip saddr 192.168.77.2 tcp dport 22 accept', rules)
        self.assertIn('iifname "mgmt0" drop', rules.split("chain forward")[1])
        self.assertIn('oifname "mgmt0" drop', rules.split("chain forward")[1])
        self.assertNotIn("hostssh0", rules)
        with self.assertRaises(ValueError):
            management.address(self.inv, "R2", ipaddress.ip_interface("192.168.30.12/24"))
