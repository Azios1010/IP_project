"""Static tests of the generated routing configuration and the fragment assembler."""
import re
import unittest

from scripts.deployment import assembler, render
from scripts.deployment.fragments import PIM, FragmentError, fragment, from_dict
from scripts.deployment.inventory import load_inventory
from scripts.routing.frr import routing_fragments
from tests.connectivity.checks import assertion
from tests.routing.checks import expected_peers
from scripts.routing.frr import load_policy

INV = load_inventory()
FRAGMENTS = routing_fragments(INV)
CONFIG = {r.name: assembler.build(r.name, FRAGMENTS)["/etc/frr/frr.conf"] for r in INV.routers()}


class AssemblerTests(unittest.TestCase):
    def test_merges_context_and_removes_duplicates(self):
        merged = assembler.merge("R4", [
            fragment("R4", PIM, [("interface to-r5", ["ip pim", "ip pim"])], owner="B"), *FRAGMENTS])
        self.assertEqual(merged["interface to-r5"],
                         ["ip ospf network point-to-point", "ip ospf cost 10", "ip pim"])

    def test_conflicting_value_is_an_error(self):
        for context, line in (("interface to-r5", "ip ospf cost 20"), ("interface lo", "ip address 1.1.1.1/32"),
                              ("router bgp 65000", "neighbor 10.2.255.5 remote-as 1")):
            with self.subTest(line=line), self.assertRaises(FragmentError):
                assembler.merge("R4", [*FRAGMENTS, fragment("R4", 60, [(context, [line])])])

    def test_member_b_is_limited_to_pim_and_igmp(self):
        for context, line in (("router ospf", "ip pim"), ("interface lan0", "ip address 1.1.1.1/24"),
                              ("", "ip route 0.0.0.0/0 Null0")):
            with self.subTest(line=line), self.assertRaises(FragmentError):
                assembler.merge("R1", [fragment("R1", PIM, [(context, [line])], owner="B")])

    def test_json_fragment_and_pim_enables_daemon(self):
        item = from_dict({"schema_version": 1, "owner": "B", "layer": 60, "device": "R1",
                          "blocks": [{"context": "", "lines": ["ip pim rp 10.2.255.5 239.0.0.0/8"]},
                                     {"context": "interface lan0", "lines": ["ip pim", "ip igmp"]}]})
        files = render.device_files(INV, "R1", "lab", [*FRAGMENTS, item])
        self.assertIn("pimd=yes", files[render.DAEMONS_PATH])
        self.assertIn(" ip igmp", files["/etc/frr/frr.conf"])
        with self.assertRaises(FragmentError):
            from_dict({"owner": "B"})


class RoutingConfigTests(unittest.TestCase):
    def test_igp_per_as(self):
        for name in ("R1", "R2", "R3"):
            self.assertIn("router rip", CONFIG[name])
            self.assertNotIn("router ospf", CONFIG[name])
        for name in ("R4", "R5", "R6", "R7", "R8", "R9"):
            self.assertIn("router ospf", CONFIG[name])
        self.assertIn(" default-information originate\n", CONFIG["R2"])
        self.assertIn(" default-information originate always\n", CONFIG["R7"])

    def test_no_igp_on_inter_as_links_and_no_management(self):
        for name, text in CONFIG.items():
            self.assertNotRegex(text, r"network 10\.255\.")
            self.assertNotIn("192.168.56", text, name)
            self.assertNotIn("redistribute", text, name)

    def test_static_routes(self):
        self.assertIn("ip route 10.2.0.0/16 10.1.12.2", CONFIG["R1"])
        self.assertIn("ip route 10.2.0.0/16 10.1.23.1", CONFIG["R3"])
        self.assertIn("ip route 10.2.0.0/16 10.3.78.1", CONFIG["R8"])
        self.assertIn("ip route 10.2.0.0/16 10.3.79.1", CONFIG["R9"])
        for name, prefix in (("R2", "10.1"), ("R4", "10.2"), ("R6", "10.2"), ("R7", "10.3")):
            self.assertIn(f"ip route {prefix}.0.0/16 Null0", CONFIG[name])

    def test_six_bgp_sessions(self):
        policy = load_policy()
        ends = sum(len(expected_peers(INV, policy, r)) for r in ("R2", "R4", "R5", "R6", "R7"))
        self.assertEqual(ends, 12)
        for name in ("R2", "R4", "R5", "R6", "R7"):
            found = sorted(re.findall(r"neighbor (\S+) remote-as", CONFIG[name]))
            self.assertEqual(found, expected_peers(INV, policy, name), name)
        self.assertNotIn("route-map", CONFIG["R5"])
        self.assertNotIn("router bgp", CONFIG["R1"])

    def test_every_ebgp_neighbor_is_filtered_both_ways(self):
        for name, neighbors in load_policy()["ebgp"].items():
            for n in neighbors:
                for direction in ("in", "out"):
                    other = "FROM" if direction == "in" else "TO"
                    self.assertIn(f"route-map RM-{name}-{other}-{n['peer']} {direction}", CONFIG[name])

    def test_passive_interfaces(self):
        for name, interface in (("R1", "lan0"), ("R3", "lan0"), ("R4", "tv0"), ("R5", "tv0"),
                                ("R6", "tv0"), ("R8", "lan0"), ("R9", "lan0")):
            self.assertIn(f"passive-interface {interface}", CONFIG[name])

    def test_assertion_operators(self):
        self.assertFalse(assertion("x", ["a"], "contains", "b")["passed"])


if __name__ == "__main__":
    unittest.main()
