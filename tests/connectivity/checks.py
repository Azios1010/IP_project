"""Live checks for TC-IP-01/02, TC-MGMT-01/02 and TC-E2E-01. Need a running lab.

Each check returns assertions {name, observed, operator, expected, passed} (SHARED_CONTRACT section 5)
so Member B's runner can wrap them.   Run:  python -m tests.connectivity.checks
"""
from __future__ import annotations

import json

from scripts.deployment.executor import Executor
from scripts.deployment.inventory import Inventory


def assertion(name, observed, operator, expected) -> dict:
    passed = {"eq": lambda: observed == expected, "contains": lambda: expected in observed,
              "absent": lambda: expected not in observed, "le": lambda: observed <= expected,
              "ge": lambda: observed >= expected}[operator]()
    return {"name": name, "observed": observed, "operator": operator, "expected": expected,
            "passed": passed}


def vtysh_json(executor: Executor, router: str, command: str) -> dict:
    result = executor.run(router, ["sudo", "vtysh", "-c", f"{command} json"])
    if not result.ok:
        raise RuntimeError(f"{router}: {command}: {result.stderr.strip()}")
    return json.loads(result.stdout)


def data_address(inv: Inventory, pc: str) -> str:
    return inv.interface(pc, "data0").ipv4


def addresses(inv: Inventory, executor: Executor) -> list[dict]:
    """TC-IP-01: every address in 05 is present on the named interface."""
    results = []
    for name in inv.devices:
        output = executor.run(name, ["ip", "-4", "-o", "addr", "show"]).stdout
        found = {(f[1], f[3]) for f in (line.split() for line in output.splitlines()) if len(f) > 3}
        for item in inv.interfaces_of(name):
            results.append(assertion(f"{name}/{item.name}", (item.name, item.cidr) in found, "eq", True))
        if name in inv.loopbacks:
            results.append(assertion(f"{name}/lo", ("lo", inv.loopbacks[name]) in found, "eq", True))
    return results


def peers(inv: Inventory, executor: Executor) -> list[dict]:
    """TC-IP-02: each end of every cabled link pings the other."""
    results = []
    for name in inv.devices:
        for item in inv.interfaces_of(name):
            if item.name == "mgmt0" or not item.peer_ip:
                continue
            if inv.links[item.link_id].type == "server-lan-alt":
                continue        # TV is not attached to the alternate LANs
            ok = executor.run(name, ["ping", "-c", "3", "-W", "2", "-I", item.name, item.peer_ip]).ok
            results.append(assertion(f"{name}->{item.peer_ip}", ok, "eq", True))
    return results


def management(inv: Inventory, executor: Executor) -> list[dict]:
    """TC-MGMT-01/02: SSH works; 192.168.56/24 is only the connected route on mgmt0."""
    results = []
    for name, device in inv.devices.items():
        results.append(assertion(f"{name} ssh", executor.run(name, ["true"]).ok, "eq", True))
        if not device.is_router:
            continue
        for prefix, entries in vtysh_json(executor, name, "show ip route").items():
            if prefix.startswith("192.168.56."):
                protocols = sorted({e["protocol"] for e in entries})
                results.append(assertion(f"{name} {prefix}", protocols, "eq", ["connected"]))
    return results


def end_to_end(inv: Inventory, executor: Executor) -> list[dict]:
    """TC-E2E-01: 12 ordered PC pairs (apply SC-P0 first)."""
    pcs = sorted(d.name for d in inv.devices.values() if d.role == "host")
    results = []
    for source in pcs:
        for target in pcs:
            if source != target:
                ok = executor.run(source, ["ping", "-c", "3", "-W", "2", data_address(inv, target)]).ok
                results.append(assertion(f"{source}->{target}", ok, "eq", True))
    return results


def report(results: list[dict]) -> int:
    failed = [r for r in results if not r["passed"]]
    for item in failed:
        print(f"FAIL {item['name']}: observed {item['observed']!r} {item['operator']} {item['expected']!r}")
    print(f"{len(results) - len(failed)}/{len(results)} assertions passed")
    return 1 if failed or not results else 0


def live_context():
    from scripts.deployment.bootstrap import ssh_executor
    from scripts.deployment.inventory import load_inventory
    from scripts.deployment.settings import load_settings

    inv = load_inventory()
    return inv, ssh_executor(load_settings(), {n: d.mgmt_ip for n, d in inv.devices.items()})


if __name__ == "__main__":
    inventory, ssh = live_context()
    raise SystemExit(report(addresses(inventory, ssh) + peers(inventory, ssh)
                            + management(inventory, ssh) + end_to_end(inventory, ssh)))
