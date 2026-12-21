"""Live checks for TC-PEER-01, TC-POL-01..04 and TC-FO-01. Restores SC-P1 at the end.

Run:  python -m tests.peering.checks
"""
from __future__ import annotations

import re
import threading
import time

from scripts.routing.scenario import ScenarioController
from tests.connectivity.checks import assertion, data_address, live_context, report, vtysh_json

# AS path of the best route at the source border router (11_PEERING_POLICY).
EXPECTED = {
    "SC-P0": {"R2": "65000 65020", "R7": "65000 65010"},
    "SC-P1": {"R2": "65020", "R7": "65010"},
    "SC-P2": {"R2": "65000 65020", "R7": "65000 65010"},
    "SC-PA": {"R2": "65020", "R7": "65000 65010"},
}
REMOTE = {"R2": "10.3.0.0/16", "R7": "10.1.0.0/16"}


def best_as_path(data: dict) -> str | None:
    for path in data.get("paths", []):
        if path.get("bestpath", {}).get("overall"):
            return path.get("aspath", {}).get("string")
    return None


def policy_paths(inv, executor, controller, settle: float = 12, sleep=time.sleep) -> list[dict]:
    results = []
    try:
        for scenario, expected in EXPECTED.items():
            controller.apply(scenario)
            sleep(settle)
            for router, path in expected.items():
                data = vtysh_json(executor, router, f"show bgp ipv4 unicast {REMOTE[router]}")
                results.append(assertion(f"{scenario} {router} best path", best_as_path(data), "eq", path))
    finally:
        controller.apply("SC-P1")
    return results


def longest_gap(ping_output: str, sent: int) -> int:
    """Longest run of missing icmp_seq values; sent if nothing was received."""
    received = sorted({int(n) for n in re.findall(r"icmp_seq=(\d+) ttl=", ping_output)})
    if not received:
        return sent
    points = [0, *received, sent + 1]
    return max(b - a - 1 for a, b in zip(points, points[1:]))


def failover(inv, executor, controller, sleep=time.sleep) -> list[dict]:
    """TC-FO-01: ping every 0.2 s across SC-P3 then SC-P4. 50 lost probes = about 10 s."""
    count, output = 200, {}

    def ping():
        output["text"] = executor.run(
            "PC1", ["ping", "-i", "0.2", "-c", str(count), data_address(inv, "PC3")], timeout=90).stdout

    controller.apply("SC-P1")
    worker = threading.Thread(target=ping)
    worker.start()
    try:
        sleep(5)
        controller.apply("SC-P3")
        sleep(15)
        controller.apply("SC-P4")
        worker.join()
    finally:
        controller.apply("SC-P1")
    return [assertion("failover longest loss (probes)", longest_gap(output.get("text", ""), count),
                      "le", 50)]


if __name__ == "__main__":
    from scripts.deployment.settings import load_settings
    from scripts.virtualbox import provision
    from scripts.virtualbox.vbox import State, VBox

    inventory, ssh = live_context()
    settings = load_settings()
    vbox, state = VBox(settings.find_vboxmanage()), State(settings.state_file)
    controller = ScenarioController(
        inventory, ssh, lambda d, slot, value: provision.set_link(vbox, state, d, slot, value))
    raise SystemExit(report(policy_paths(inventory, ssh, controller)
                            + failover(inventory, ssh, controller)))
