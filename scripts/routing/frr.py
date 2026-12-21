"""A13-A15: turn the inventory and configs/routers/routing_policy.json into FRR fragments."""
from __future__ import annotations

import ipaddress
import json
from dataclasses import dataclass

from scripts.deployment import fragments as fr
from scripts.deployment.inventory import REPO_ROOT, Inventory

POLICY_FILE = REPO_ROOT / "configs" / "routers" / "routing_policy.json"
BASELINE_SCENARIO = "SC-P1"
AF = "address-family ipv4 unicast"


def load_policy(path=POLICY_FILE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class PeeringState:
    """Declarative target of one scenario row."""
    scenario_id: str
    peer_shutdown: bool
    link_down: bool
    local_pref: dict          # router -> {"peer": int, "transit": int}


def peering_state(inv: Inventory, scenario_id: str) -> PeeringState:
    row = inv.scenarios[scenario_id]
    session = row["peering_session"]

    def lp(value: str, default: int) -> int:
        return default if value == "-" else int(value)

    return PeeringState(
        scenario_id,
        peer_shutdown=session.startswith("shutdown"),
        link_down="L04 down" in session,
        local_pref={
            "R2": {"peer": lp(row["isp1_lp_peer"], 200), "transit": lp(row["isp1_lp_transit"], 100)},
            "R7": {"peer": lp(row["isp2_lp_peer"], 200), "transit": lp(row["isp2_lp_transit"], 100)},
        })


def address_on(inv: Inventory, router: str, link_id: str) -> str:
    for item in inv.interfaces_of(router):
        if item.link_id == link_id:
            return item.ipv4
    raise KeyError(f"{router} is not on {link_id}")


def _network(cidr: str) -> str:
    return str(ipaddress.ip_interface(cidr).network)


def _igp_prefixes(inv: Inventory, router: str, protocol: str) -> list[str]:
    items = [i for i in inv.interfaces_of(router) if i.routing.split()[0] == protocol]
    return [_network(i.cidr) for i in items] + [inv.loopbacks[router]]


def _passive(inv: Inventory, router: str) -> list[str]:
    return [i.name for i in inv.interfaces_of(router) if i.routing.endswith("passive")]


def _base(inv, policy, device) -> list[fr.Fragment]:
    name = device.name
    base = fr.fragment(name, fr.BASE, [("", [f"hostname {name}", "log syslog informational",
                                             "service integrated-vtysh-config"])])
    interfaces = [("interface lo", [f"ip address {inv.loopbacks[name]}"])]
    statics = []
    aggregate = policy["aggregates"].get(str(device.asn))
    if device.bgp_role.startswith("eBGP"):
        statics.append(f"ip route {aggregate} Null0")
    rpf = policy["rpf_static"]
    if name in rpf["routers"]:
        uplink = next(i for i in inv.interfaces_of(name)
                      if i.name.startswith("to-r") and i.peer_ip)
        statics.append(f"ip route {rpf['prefix']} {uplink.peer_ip}")
    if statics:
        interfaces.append(("", statics))
    return [base, fr.fragment(name, fr.INTERFACE, interfaces)]


def _rip(inv, policy, device) -> fr.Fragment:
    lines = ["version 2"]
    lines += [f"network {p}" for p in _igp_prefixes(inv, device.name, "RIPv2")]
    lines += [f"passive-interface {n}" for n in _passive(inv, device.name)]
    if device.name in policy["default_originate"]:
        lines.append(policy["default_originate"][device.name])
    return fr.fragment(device.name, fr.IGP, [("router rip", lines)])


def _ospf(inv, policy, device) -> fr.Fragment:
    name = device.name
    lines = [f"ospf router-id {device.loopback}"]
    lines += [f"network {p} area 0" for p in _igp_prefixes(inv, name, "OSPF")]
    lines += [f"passive-interface {n}" for n in _passive(inv, name)]
    if name in policy["default_originate"]:
        lines.append(policy["default_originate"][name])
    blocks = [("router ospf", lines)]
    for item in inv.interfaces_of(name):
        if item.routing == "OSPF":
            blocks.append((f"interface {item.name}", ["ip ospf network point-to-point",
                                                      f"ip ospf cost {policy['ospf_cost']}"]))
    return fr.fragment(name, fr.IGP, blocks)


def names(router: str, peer: str) -> dict[str, str]:
    """Policy object names for one eBGP neighbor."""
    return {"rm_in": f"RM-{router}-FROM-{peer}", "rm_out": f"RM-{router}-TO-{peer}",
            "pl_in": f"PL-{router}-FROM-{peer}", "pl_out": f"PL-{router}-TO-{peer}"}


def _bgp(inv, policy, device, state: PeeringState) -> list[fr.Fragment]:
    name = device.name
    context = f"router bgp {device.asn}"
    keepalive, hold = policy["bgp_timers"]
    session = [f"bgp router-id {device.loopback}", f"timers bgp {keepalive} {hold}"]
    family: list[str] = []
    prefix_lists: list[str] = []
    route_maps: list[tuple[str, list[str]]] = []
    if device.bgp_role.startswith("eBGP"):
        family.append(f"network {policy['aggregates'][str(device.asn)]}")

    for neighbor in policy["ebgp"].get(name, []):
        peer = inv.device(neighbor["peer"])
        address = address_on(inv, peer.name, neighbor["link"])
        label = names(name, peer.name)
        session.append(f"neighbor {address} remote-as {peer.asn}")
        if neighbor["link"] == policy["peering_link"] and state.peer_shutdown:
            session.append(f"neighbor {address} shutdown")
        family += [f"neighbor {address} route-map {label['rm_in']} in",
                   f"neighbor {address} route-map {label['rm_out']} out",
                   f"neighbor {address} soft-reconfiguration inbound"]
        for direction in ("in", "out"):
            prefixes = neighbor["import" if direction == "in" else "export"]
            prefix_lists += [f"ip prefix-list {label['pl_' + direction]} seq {5 * n} permit {p}"
                             for n, p in enumerate(prefixes, start=1)]
        lines_in = [f"match ip address prefix-list {label['pl_in']}"]
        preference = state.local_pref.get(name, {}).get(neighbor["relation"])
        if preference is not None:
            lines_in.append(f"set local-preference {preference}")
        route_maps.append((f"route-map {label['rm_in']} permit 10", lines_in))
        route_maps.append((f"route-map {label['rm_out']} permit 10",
                           [f"match ip address prefix-list {label['pl_out']}"]))

    if name in policy["ibgp_mesh"]:
        for other in policy["ibgp_mesh"]:
            if other == name:
                continue
            address = inv.device(other).loopback
            session += [f"neighbor {address} remote-as {device.asn}",
                        f"neighbor {address} update-source lo"]
            if name in policy["next_hop_self"]:
                family.append(f"neighbor {address} next-hop-self")

    result = [fr.fragment(name, fr.BGP, [(context, session), (f"{context} / {AF}", family)])]
    if prefix_lists:
        result.append(fr.fragment(name, fr.POLICY, [("", prefix_lists)] + route_maps))
    return result


def routing_fragments(inv: Inventory, scenario_id: str = BASELINE_SCENARIO,
                      policy: dict | None = None) -> list[fr.Fragment]:
    policy = policy or load_policy()
    state = peering_state(inv, scenario_id)
    result: list[fr.Fragment] = []
    for device in inv.routers():
        result += _base(inv, policy, device)
        if device.igp == "RIPv2":
            result.append(_rip(inv, policy, device))
        elif device.igp == "OSPF":
            result.append(_ospf(inv, policy, device))
        if device.bgp_role != "-":
            result += _bgp(inv, policy, device, state)
    return result
