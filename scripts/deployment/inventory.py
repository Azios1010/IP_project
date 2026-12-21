"""A06: load topology/*.csv into typed objects. Pure: reads files, changes nothing."""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOPOLOGY_DIR = REPO_ROOT / "topology"


class InventoryError(Exception):
    """A CSV is missing, has the wrong columns or holds a value that cannot be parsed."""


@dataclass(frozen=True)
class Device:
    name: str
    role: str
    as_name: str
    asn: int
    igp: str          # "RIPv2", "OSPF" or "-"
    bgp_role: str
    loopback: str     # "" for hosts
    mgmt_ip: str

    @property
    def is_router(self) -> bool:
        return "router" in self.role


@dataclass(frozen=True)
class Interface:
    device: str
    slot: int         # VirtualBox NIC slot
    name: str         # logical and guest interface name
    link_id: str
    mode: str         # "hostonly" or "intnet"
    intnet: str
    peer_device: str
    ip_prefix: str    # value in interfaces.csv
    ipv4: str         # value in addressing.csv
    prefix_len: int
    gateway: str
    routing: str
    peer_ip: str

    @property
    def cidr(self) -> str:
        return f"{self.ipv4}/{self.prefix_len}"


@dataclass(frozen=True)
class Link:
    link_id: str
    a: str
    b: str
    subnet: str
    type: str
    intnet: str
    optional: bool


@dataclass
class Inventory:
    devices: dict[str, Device]
    interfaces: list[Interface]
    links: dict[str, Link]
    loopbacks: dict[str, str]          # device -> cidr from addressing.csv
    scenarios: dict[str, dict]
    tv_profiles: dict[str, dict]
    qos_classes: list[dict]
    services: dict[str, str]
    profiles: dict[str, dict] = field(default_factory=dict)
    addressing_rows: list[dict] = field(default_factory=list)

    def device(self, name: str) -> Device:
        try:
            return self.devices[name]
        except KeyError:
            raise InventoryError(f"unknown device {name!r}") from None

    def interfaces_of(self, name: str) -> list[Interface]:
        return sorted((i for i in self.interfaces if i.device == name), key=lambda i: i.slot)

    def interface(self, device: str, if_name: str) -> Interface:
        for item in self.interfaces_of(device):
            if item.name == if_name:
                return item
        raise InventoryError(f"{device} has no interface {if_name!r}")

    def routers(self) -> list[Device]:
        return [d for d in self.devices.values() if d.is_router]


def _read(directory: Path, name: str, columns: set[str]) -> list[dict]:
    path = directory / name
    if not path.is_file():
        raise InventoryError(f"missing file {name}")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = columns - set(reader.fieldnames or [])
        if missing:
            raise InventoryError(f"{name}: missing columns {sorted(missing)}")
        rows = list(reader)
    if not rows:
        raise InventoryError(f"{name}: no rows")
    for number, row in enumerate(rows, start=2):
        if None in row or any(value is None for value in row.values()):
            raise InventoryError(f"{name}:{number}: wrong number of fields")
    return rows


def _keyed(rows: list[dict], key: str, name: str) -> dict[str, dict]:
    result: dict[str, dict] = {}
    for row in rows:
        if row[key] in result:
            raise InventoryError(f"{name}: duplicate {key} {row[key]!r}")
        result[row[key]] = row
    return result


def _int(value: str, what: str) -> int:
    try:
        return int(value)
    except ValueError:
        raise InventoryError(f"{what}: {value!r} is not an integer") from None


def load_inventory(directory: Path | str = TOPOLOGY_DIR) -> Inventory:
    directory = Path(directory)
    device_rows = _keyed(_read(directory, "devices.csv", {
        "device", "role", "as_name", "asn", "igp", "bgp_role", "loopback", "mgmt_ip"}),
        "device", "devices.csv")
    devices = {
        name: Device(name, r["role"], r["as_name"], _int(r["asn"], f"devices.csv {name} asn"),
                     r["igp"], r["bgp_role"], r["loopback"], r["mgmt_ip"])
        for name, r in device_rows.items()
    }

    address_rows = _read(directory, "addressing.csv", {
        "device", "if_name", "segment", "ipv4", "prefix_len", "peer_ip", "default_gateway", "routing"})
    addresses: dict[tuple[str, str], dict] = {}
    for row in address_rows:
        key = (row["device"], row["if_name"])
        if key in addresses:
            raise InventoryError(f"addressing.csv: duplicate {key}")
        addresses[key] = row

    interfaces = []
    for row in _read(directory, "interfaces.csv", {
            "device", "vbox_slot", "if_name", "link_id", "mode", "intnet", "peer_device", "ip_prefix"}):
        key = (row["device"], row["if_name"])
        address = addresses.get(key)
        if address is None:
            raise InventoryError(f"addressing.csv has no row for {key}")
        interfaces.append(Interface(
            row["device"], _int(row["vbox_slot"], f"{key} vbox_slot"), row["if_name"], row["link_id"],
            row["mode"], row["intnet"], row["peer_device"], row["ip_prefix"], address["ipv4"],
            _int(address["prefix_len"], f"{key} prefix_len"), address["default_gateway"],
            address["routing"], address["peer_ip"]))

    links = {
        name: Link(name, r["endpoint_a"], r["endpoint_b"], r["subnet"], r["type"], r["intnet"],
                   r["optional"] == "yes")
        for name, r in _keyed(_read(directory, "links.csv", {
            "link_id", "endpoint_a", "endpoint_b", "subnet", "type", "intnet", "optional"}),
            "link_id", "links.csv").items()
    }

    return Inventory(
        devices=devices,
        interfaces=interfaces,
        links=links,
        loopbacks={d: f"{r['ipv4']}/{r['prefix_len']}" for (d, i), r in addresses.items() if i == "lo"},
        scenarios=_keyed(_read(directory, "scenarios.csv", {
            "scenario_id", "group", "peering_session", "isp1_lp_peer", "isp1_lp_transit",
            "isp2_lp_peer", "isp2_lp_transit"}), "scenario_id", "scenarios.csv"),
        tv_profiles=_keyed(_read(directory, "tv_profiles.csv", {
            "profile_id", "vm", "if_name", "intnet", "link_id", "ipv4"}), "profile_id", "tv_profiles.csv"),
        qos_classes=_read(directory, "qos_classes.csv", {"class_id", "flow", "src_ip", "dst_ip"}),
        services={k: r["value"] for k, r in _keyed(
            _read(directory, "services.csv", {"key", "value"}), "key", "services.csv").items()},
        profiles=_keyed(_read(directory, "resource_profiles.csv", {
            "profile", "devices", "ram_mib_per_vm", "vcpu_per_vm"}), "profile", "resource_profiles.csv"),
        addressing_rows=address_rows,
    )
