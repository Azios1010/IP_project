"""A07: static topology checks (TC-TOP-01). Returns every problem found, not just the first."""
from __future__ import annotations

import ipaddress
from collections import Counter

from .inventory import Inventory

MAX_VBOX_NICS = 8
MAX_IFNAME = 15
MGMT_NET = ipaddress.ip_network("192.168.56.0/24")


def validate(inv: Inventory) -> list[str]:
    errors: list[str] = []
    errors += _counts(inv)
    errors += _nics(inv)
    errors += _addresses(inv)
    errors += _links(inv)
    errors += _references(inv)
    return errors


def _counts(inv: Inventory) -> list[str]:
    errors = []
    routers = len(inv.routers())
    pcs = sum(1 for d in inv.devices.values() if d.role == "host")
    servers = sum(1 for d in inv.devices.values() if d.role == "server")
    ases = len({d.asn for d in inv.devices.values()})
    default_links = sum(1 for link in inv.links.values() if link.type != "server-lan-alt")
    for label, got, want in (("routers", routers, 9), ("PCs", pcs, 4), ("servers", servers, 1),
                             ("ASes", ases, 3), ("default links", default_links, 14)):
        if got != want:
            errors.append(f"expected {want} {label}, found {got}")
    return errors


def _nics(inv: Inventory) -> list[str]:
    errors = []
    for name in {i.device for i in inv.interfaces} - set(inv.devices):
        errors.append(f"interfaces.csv: unknown device {name}")
    for name in inv.devices:
        items = inv.interfaces_of(name)
        slots = [i.slot for i in items]
        if slots != list(range(1, len(items) + 1)):
            errors.append(f"{name}: NIC slots must be 1..n without gaps, got {slots}")
        if len(items) > MAX_VBOX_NICS:
            errors.append(f"{name}: more than {MAX_VBOX_NICS} NICs")
        for if_name, count in Counter(i.name for i in items).items():
            if count > 1:
                errors.append(f"{name}: duplicate interface {if_name}")
        if not items or items[0].name != "mgmt0" or items[0].mode != "hostonly":
            errors.append(f"{name}: slot 1 must be the host-only mgmt0")
        for item in items:
            if len(item.name) > MAX_IFNAME:
                errors.append(f"{name}: interface name {item.name} is longer than {MAX_IFNAME}")
            if item.mode not in ("hostonly", "intnet"):
                errors.append(f"{name}/{item.name}: unknown mode {item.mode}")
    return errors


def _addresses(inv: Inventory) -> list[str]:
    errors = []
    seen: dict[str, str] = {}
    subnets: dict[ipaddress.IPv4Network, set[str]] = {}
    for row in inv.addressing_rows:
        where = f"{row['device']}/{row['if_name']}"
        if row["device"] not in inv.devices:
            errors.append(f"addressing.csv: unknown device {row['device']}")
            continue
        try:
            iface = ipaddress.ip_interface(f"{row['ipv4']}/{row['prefix_len']}")
        except ValueError as exc:
            errors.append(f"{where}: {exc}")
            continue
        if str(iface.ip) in seen:
            errors.append(f"duplicate IP {iface.ip}: {seen[str(iface.ip)]} and {where}")
        seen[str(iface.ip)] = where
        net = iface.network
        subnets.setdefault(net, set()).add(row["segment"])
        if net.prefixlen <= 30 and iface.ip in (net.network_address, net.broadcast_address):
            errors.append(f"{where}: {iface.ip} is the network or broadcast address of {net}")
        for column, expected in (("netmask", net.netmask), ("network", net.network_address),
                                 ("broadcast", net.broadcast_address)):
            value = row.get(column, "")
            if value and value != str(expected) and net.prefixlen < 32:
                errors.append(f"{where}: {column} {value} does not match {net}")
        gateway = row["default_gateway"]
        if gateway:
            try:
                if ipaddress.ip_address(gateway) not in net:
                    errors.append(f"{where}: gateway {gateway} outside {net}")
            except ValueError:
                errors.append(f"{where}: bad gateway {gateway}")

    ordered = sorted(subnets)
    for index, first in enumerate(ordered):
        for second in ordered[index + 1:]:
            if first.overlaps(second) and first.prefixlen < 32 and second.prefixlen < 32:
                errors.append(f"subnet overlap: {first} and {second}")
    for net, segments in subnets.items():
        if len(segments) > 1 and net.prefixlen < 32:
            errors.append(f"{net} is used by several segments: {sorted(segments)}")

    for item in inv.interfaces:
        where = f"{item.device}/{item.name}"
        if item.ip_prefix != item.cidr:
            errors.append(f"{where}: interfaces.csv {item.ip_prefix} != addressing.csv {item.cidr}")
    for name, device in inv.devices.items():
        items = {i.name: i for i in inv.interfaces_of(name)}
        mgmt = items.get("mgmt0")
        if mgmt and (mgmt.ipv4 != device.mgmt_ip or mgmt.ipv4 not in [str(h) for h in MGMT_NET.hosts()]):
            errors.append(f"{name}: management address mismatch ({mgmt.ipv4}, {device.mgmt_ip})")
        if mgmt and mgmt.gateway:
            errors.append(f"{name}: mgmt0 must not have a gateway")
        if device.is_router and inv.loopbacks.get(name) != f"{device.loopback}/32":
            errors.append(f"{name}: loopback differs between devices.csv and addressing.csv")
    return errors


def _links(inv: Inventory) -> list[str]:
    errors = []
    for link in inv.links.values():
        try:
            net = ipaddress.ip_network(link.subnet)
        except ValueError as exc:
            errors.append(f"{link.link_id}: {exc}")
            continue
        for end in (link.a, link.b):
            if end not in inv.devices:
                errors.append(f"{link.link_id}: unknown device {end}")
        # TV has one data NIC, so alternate TV links only have the router side in interfaces.csv.
        ends = [i for i in inv.interfaces if i.link_id == link.link_id]
        expected = {link.a, link.b} - ({"TV"} if link.type == "server-lan-alt" else set())
        if {i.device for i in ends} != expected:
            errors.append(f"{link.link_id}: interfaces on {sorted(i.device for i in ends)}, "
                          f"expected {sorted(expected)}")
        for item in ends:
            if item.intnet != link.intnet:
                errors.append(f"{link.link_id}: {item.device} intnet {item.intnet} != {link.intnet}")
            try:
                inside = ipaddress.ip_address(item.ipv4) in net
            except ValueError:
                inside = False
            if not inside or item.prefix_len != net.prefixlen:
                errors.append(f"{link.link_id}: {item.device} {item.cidr} not in {link.subnet}")
    return errors


def _references(inv: Inventory) -> list[str]:
    errors = []
    for name, profile in inv.tv_profiles.items():
        if profile["vm"] not in inv.devices:
            errors.append(f"tv_profiles {name}: unknown vm {profile['vm']}")
        link = inv.links.get(profile["link_id"])
        if link is None:
            errors.append(f"tv_profiles {name}: unknown link {profile['link_id']}")
        elif link.intnet != profile["intnet"]:
            errors.append(f"tv_profiles {name}: intnet differs from {link.link_id}")
    for name, row in inv.profiles.items():
        for device in row["devices"].split():
            if device not in inv.devices:
                errors.append(f"resource_profiles {name}: unknown device {device}")
    for row in inv.qos_classes:
        for column in ("src_device", "dst_device"):
            if row.get(column, "-") != "-" and row[column] not in inv.devices:
                errors.append(f"qos_classes {row['class_id']}: unknown device {row[column]}")
    for name, row in inv.scenarios.items():
        for column in ("isp1_lp_peer", "isp1_lp_transit", "isp2_lp_peer", "isp2_lp_transit"):
            if row[column] != "-" and not row[column].isdigit():
                errors.append(f"scenarios {name}: {column} must be a number or -")
        if row.get("tv_link") and row["tv_link"] not in inv.links:
            errors.append(f"scenarios {name}: unknown tv_link {row['tv_link']}")
    rp = inv.services.get("pim_rp_address")
    if rp and rp not in {d.loopback for d in inv.devices.values()}:
        errors.append(f"services: pim_rp_address {rp} is not a router loopback")
    return errors
