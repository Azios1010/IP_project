"""Apply and verify the repository's BGP peering scenarios on VMware."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import shlex
import time

from scripts.deployment.inventory import REPO_ROOT, load_inventory
from scripts.routing.frr import load_policy, names
from scripts.routing.scenario import ScenarioController
from scripts.vmware import baseline as vm, multicast
from tests.peering.checks import EXPECTED, REMOTE, best_as_path, longest_gap


RUNTIME = REPO_ROOT / ".runtime" / "peering"
BORDERS = ("R2", "R7")
TRANSIT = {"R2": "to-r4", "R7": "to-r6"}
DIRECT = {"R2": "to-r7", "R7": "to-r2"}
PEERS = {"R2": "10.255.27.2", "R7": "10.255.27.1"}
EXPECTED_ALL = {**EXPECTED, "SC-P3": EXPECTED["SC-P0"], "SC-P4": EXPECTED["SC-P1"]}


def apply(inventory, machines, auth, scenario):
    plan = ScenarioController(inventory).plan(scenario)
    up = scenario not in {"SC-P0", "SC-P3"}

    def change(node):
        link = f"ip link set dev {DIRECT[node]} {'up' if up else 'down'}"
        commands = shlex.join(plan.vtysh[node][1:])
        if scenario == "SC-P3":
            body = link
        else:
            body = "set -e\n" + (f"{link}\n{commands}" if up else f"{commands}\n{link}")
        vm.guest(machines[node], auth, body, root=True)

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(change, BORDERS))


def observed(inventory, machines, auth, node):
    remote = "PC3" if node == "R2" else "PC1"
    target = inventory.interface(remote, "data0").ipv4
    query = (f"vtysh -c 'show bgp ipv4 unicast {REMOTE[node]} json'; echo ROUTE-OUTPUT; "
             f"ip -j route get {target}; echo BGP-PEERS; "
             "vtysh -c 'show bgp ipv4 unicast summary json'")
    response = vm.guest(machines[node], auth, query, root=True)
    route, rest = response.split("\nROUTE-OUTPUT\n", 1)
    fib, summary = rest.split("\nBGP-PEERS\n", 1)
    paths = json.loads(route)
    chosen = best_as_path(paths)
    peers = json.loads(summary)
    peer = peers.get("ipv4Unicast", peers).get("peers", {}).get(PEERS[node], {})
    return {"as_path": chosen, "egress": json.loads(fib)[0].get("dev"),
            "session": peer.get("state", "absent"), "bgp": paths}


def settle(inventory, machines, auth, scenario):
    def inspect(node):
        expected = EXPECTED_ALL[scenario][node]
        egress = DIRECT[node] if len(expected.split()) == 1 else TRANSIT[node]
        should_establish = scenario not in {"SC-P0", "SC-P3"}
        value = multicast.retry(f"{scenario} {node}",
                                lambda: observed(inventory, machines, auth, node),
                                lambda v: (v["as_path"] == expected and v["egress"] == egress
                                           and (v["session"] == "Established") == should_establish),
                                timeout=55)
        return node, value

    with ThreadPoolExecutor(max_workers=2) as pool:
        return dict(pool.map(inspect, BORDERS))


def scenario(inventory, machines, auth, name):
    apply(inventory, machines, auth, name)
    result = settle(inventory, machines, auth, name)
    paths = ", ".join(f"{router}={value['as_path']} via {value['egress']}"
                      for router, value in result.items())
    print(f"{name}: {paths}", flush=True)
    return result


def connectivity_matrix(inventory, machines, auth):
    def check_source(node):
        targets = [inventory.interface(pc, "data0").ipv4 for pc in vm.PCS if pc != node]
        commands = [f"ping -I data0 -q -c 3 -i .2 -W 2 {address}" for address in targets]
        return vm.guest(machines[node], auth, "set -e\n" + "\n".join(commands), root=True)

    with ThreadPoolExecutor(max_workers=3) as pool:
        records = dict(zip(vm.PCS, pool.map(check_source, vm.PCS)))
    if any(value.count("3 received") != 3 for value in records.values()):
        raise vm.BaselineError("SC-P0/P1/P2 connectivity matrix did not receive all requested probes")
    return records


def check(inventory, machines, auth):
    data = {"mode": "live", "utc": datetime.now(timezone.utc).isoformat(), "status": "ERROR", "scenarios": {}}
    try:
        dst = inventory.interface("PC3", "data0").ipv4
        src = inventory.interface("PC1", "data0").ipv4
        for name in EXPECTED:
            state = scenario(inventory, machines, auth, name)
            data["scenarios"][name] = state
            state["ping"] = vm.guest(machines["PC1"], auth, f"ping -c 3 -W 2 {dst}")
        data["scenarios"]["SC-PA"]["trace_forward"] = vm.guest(
            machines["PC1"], auth, f"traceroute -I -n -q 1 -w 1 {dst}", root=True)
        data["scenarios"]["SC-PA"]["trace_reverse"] = vm.guest(
            machines["PC3"], auth, f"traceroute -I -n -q 1 -w 1 {src}", root=True)
        scenario(inventory, machines, auth, "SC-P1")
        with ThreadPoolExecutor(max_workers=1) as pool:
            ping = pool.submit(vm.guest, machines["PC1"], auth,
                               f"ping -D -i .2 -W 2 -c 240 {dst}; true", root=True)
            time.sleep(8)
            data["scenarios"]["SC-P3"] = scenario(inventory, machines, auth, "SC-P3")
            data["scenarios"]["SC-P4"] = scenario(inventory, machines, auth, "SC-P4")
            ping_log = ping.result()
        loss = longest_gap(ping_log, 240)
        data["failover"] = {"longest_loss_packets": loss, "seconds": loss * .2, "ping": ping_log}
        if loss > 50:
            raise vm.BaselineError(f"TC-FO-01 lost {loss} successive probes")
        print(f"PASS TC-FO-01 longest gap {loss} probes ({loss * .2:.1f}s)", flush=True)
        policy = load_policy()
        for node in BORDERS:
            for neighbor in policy["ebgp"][node]:
                peer = next(i.peer_ip for i in inventory.interfaces_of(node) if i.link_id == neighbor["link"])
                answer = vm.guest(machines[node], auth,
                                  f"vtysh -c 'show bgp ipv4 unicast neighbors {peer} advertised-routes json'",
                                  root=True)
                reported = json.loads(answer).get("advertisedRoutes", {})
                if set(reported) != set(neighbor["export"]):
                    raise vm.BaselineError(f"Unexpected export on {node}->{neighbor['peer']}: {list(reported)}")
                data.setdefault("advertised", {})[names(node, neighbor["peer"])["pl_out"]] = sorted(reported)
        print("PASS exact export filters on both border routers", flush=True)
        data["status"] = "PASS"
    except vm.BaselineError as error:
        data["reason"] = str(error)
        raise
    finally:
        try:
            scenario(inventory, machines, auth, "SC-P0")
        finally:
            RUNTIME.mkdir(parents=True, exist_ok=True)
            (RUNTIME / "live-check.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "scenario"))
    parser.add_argument("name", nargs="?", choices=tuple(EXPECTED_ALL))
    args = parser.parse_args()
    inventory, machines, auth = load_inventory(), multicast.paths(), vm.credentials()
    if args.action == "scenario":
        if args.name is None:
            parser.error("scenario requires a name")
        scenario(inventory, machines, auth, args.name)
    else:
        check(inventory, machines, auth)


if __name__ == "__main__":
    try:
        main()
    except vm.BaselineError as exc:
        raise SystemExit(str(exc)) from None
