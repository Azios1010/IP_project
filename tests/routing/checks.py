"""Live checks for TC-RIP-01, TC-OSPF-01, TC-BGP-01..03 (baseline SC-P1).

Run:  python -m tests.routing.checks
"""
from __future__ import annotations

from scripts.routing.frr import address_on, load_policy
from tests.connectivity.checks import assertion, live_context, report, vtysh_json


def established(summary: dict) -> list[str]:
    body = summary.get("ipv4Unicast", summary)
    return sorted(ip for ip, peer in body.get("peers", {}).items() if peer.get("state") == "Established")


def expected_peers(inv, policy, router: str) -> list[str]:
    result = [address_on(inv, n["peer"], n["link"]) for n in policy["ebgp"].get(router, [])]
    if router in policy["ibgp_mesh"]:
        result += [inv.device(o).loopback for o in policy["ibgp_mesh"] if o != router]
    return sorted(result)


def igp(inv, executor) -> list[dict]:
    """Each router learns every other loopback of its own AS through its IGP."""
    results = []
    protocols = {"RIPv2": "rip", "OSPF": "ospf"}
    for router in inv.routers():
        table = vtysh_json(executor, router.name, "show ip route")
        for other in inv.routers():
            if other.name == router.name or other.asn != router.asn:
                continue
            seen = [e["protocol"] for e in table.get(inv.loopbacks[other.name], []) if e.get("selected")]
            results.append(assertion(f"{router.name} route to {other.name}", seen, "contains",
                                     protocols[router.igp]))
    return results


def bgp(inv, executor) -> list[dict]:
    policy = load_policy()
    results = []
    for router in inv.routers():
        if router.bgp_role == "-":
            continue
        summary = vtysh_json(executor, router.name, "show bgp ipv4 unicast summary")
        results.append(assertion(f"{router.name} sessions", established(summary), "eq",
                                 expected_peers(inv, policy, router.name)))
    table = vtysh_json(executor, "R5", "show ip route")
    for prefix in ("10.1.0.0/16", "10.3.0.0/16"):
        seen = [e["protocol"] for e in table.get(prefix, [])]
        results.append(assertion(f"R5 has {prefix}", seen, "contains", "bgp"))
    for router, neighbors in policy["ebgp"].items():
        for neighbor in neighbors:
            address = address_on(inv, neighbor["peer"], neighbor["link"])
            sent = vtysh_json(executor, router,
                              f"show bgp ipv4 unicast neighbors {address} advertised-routes")
            results.append(assertion(f"{router}->{neighbor['peer']} export",
                                     sorted(sent.get("advertisedRoutes", {})), "eq",
                                     sorted(neighbor["export"])))
    return results


if __name__ == "__main__":
    inventory, ssh = live_context()
    raise SystemExit(report(igp(inventory, ssh) + bgp(inventory, ssh)))
