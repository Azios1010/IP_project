"""Static/mock tests of the peering scenarios."""
import unittest

from scripts.deployment.inventory import load_inventory
from scripts.routing.frr import peering_state, routing_fragments
from scripts.routing.scenario import ScenarioController, ScenarioError
from tests.peering.checks import best_as_path, longest_gap

INV = load_inventory()


class ScenarioTests(unittest.TestCase):
    def test_states_match_the_design_table(self):
        p0, pa, p3 = (peering_state(INV, s) for s in ("SC-P0", "SC-PA", "SC-P3"))
        self.assertTrue(p0.peer_shutdown)
        self.assertEqual(pa.local_pref["R2"]["peer"], 200)
        self.assertEqual(pa.local_pref["R7"]["peer"], 50)
        self.assertTrue(p3.link_down)
        self.assertFalse(peering_state(INV, "SC-P4").link_down)

    def test_plan_commands_and_cables(self):
        controller = ScenarioController(INV)
        state = controller.plan("SC-P3")
        self.assertEqual(state.cables, [("R2", 5, "off"), ("R7", 5, "off")])
        self.assertIn("no neighbor 10.255.27.2 shutdown", state.vtysh["R2"])
        self.assertIn("neighbor 10.255.27.1 shutdown", controller.plan("SC-P0").vtysh["R7"])

    def test_dry_run_needs_no_lab_and_unknown_ids_fail(self):
        self.assertFalse(ScenarioController(INV).apply("SC-P1", dry_run=True).applied)
        with self.assertRaises(ScenarioError):
            ScenarioController(INV).plan("SC-XX")

    def test_shutdown_is_rendered_for_p0(self):
        lines = [line for f in routing_fragments(INV, "SC-P0") for b in f.blocks for line in b.lines]
        self.assertIn("neighbor 10.255.27.2 shutdown", lines)

    def test_parsers(self):
        data = {"paths": [{"aspath": {"string": "65000 65020"}},
                          {"aspath": {"string": "65020"}, "bestpath": {"overall": True}}]}
        self.assertEqual(best_as_path(data), "65020")
        output = "".join(f"64 bytes: icmp_seq={n} ttl=60 time=1 ms\n" for n in (1, 2, 6, 10))
        self.assertEqual(longest_gap(output, 10), 3)
        self.assertEqual(longest_gap("", 10), 10)


if __name__ == "__main__":
    unittest.main()
