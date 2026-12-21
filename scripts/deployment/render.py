"""A12: guest files other than frr.conf (netplan, sysctl, firewall, FRR daemons list)."""
from __future__ import annotations

import hashlib
import json

from .inventory import REPO_ROOT, Inventory

HOSTS_DIR = REPO_ROOT / "configs" / "hosts"
HOST_IP = "192.168.56.1"

NETPLAN_PATH = "/etc/netplan/50-ipnet.yaml"
BOOTSTRAP_PATH = "/etc/netplan/01-ipnet-bootstrap.yaml"
SYSCTL_PATH = "/etc/sysctl.d/90-ipnet.conf"
NFT_PATH = "/etc/nftables.conf"
DAEMONS_PATH = "/etc/frr/daemons"

MGMT_DHCP, MGMT_STATIC, FULL = "mgmt-dhcp", "mgmt-static", "full"


def mac_address(lab_id: str, inv: Inventory, device: str, slot: int) -> str:
    """02 + 3 bytes hash(lab_id) + device index + slot. Deterministic, locally administered."""
    digest = hashlib.sha256(lab_id.encode("utf-8")).digest()[:3]
    index = list(inv.devices).index(device) + 1
    return ":".join(f"{b:02x}" for b in (0x02, *digest, index, slot))


def netplan(inv: Inventory, device: str, lab_id: str, stage: str = FULL) -> str:
    """mgmt-dhcp: stage 5 (rename, DHCP + static). mgmt-static: stage 6. full: data plane too."""
    if stage not in (MGMT_DHCP, MGMT_STATIC, FULL):
        raise ValueError(stage)
    ethernets = {}
    for item in inv.interfaces_of(device):
        entry = {"match": {"macaddress": mac_address(lab_id, inv, device, item.slot)},
                 "set-name": item.name, "optional": True, "dhcp4": False, "dhcp6": False,
                 "link-local": []}
        if item.name == "mgmt0":
            entry["addresses"] = [item.cidr]
            if stage == MGMT_DHCP:
                entry["dhcp4"] = True
                entry["dhcp-identifier"] = "mac"
                entry["dhcp4-overrides"] = {"use-routes": False, "use-dns": False}
        elif stage == FULL:
            entry["addresses"] = [item.cidr]
            if item.gateway:
                entry["routes"] = [{"to": "0.0.0.0/0", "via": item.gateway}]
        ethernets[item.name] = entry
    # JSON is valid YAML, which avoids a YAML dependency.
    return json.dumps({"network": {"version": 2, "renderer": "networkd", "ethernets": ethernets}},
                      indent=2) + "\n"


def sysctl(inv: Inventory, device: str) -> str:
    forward = 1 if inv.device(device).is_router else 0
    lines = [f"net.ipv4.ip_forward = {forward}"]
    if forward:
        # Asymmetric paths and unadvertised 10.255/16 sources are expected (09_IGP_DESIGN).
        names = ["all", "default"] + [i.name for i in inv.interfaces_of(device)]
        lines += [f"net.ipv4.conf.{n}.rp_filter = 0" for n in names]
    return "\n".join(lines) + "\n"


def firewall() -> str:
    return (HOSTS_DIR / "ipnet-mgmt.nft").read_text(encoding="utf-8").replace("$HOST_IP", HOST_IP)


def frr_daemons(inv: Inventory, device: str, pim: bool = False) -> str:
    info = inv.device(device)
    enabled = {"bgpd": info.bgp_role != "-", "ospfd": info.igp == "OSPF",
               "ripd": info.igp == "RIPv2", "pimd": pim, "staticd": True}
    lines = [f"{name}={'yes' if on else 'no'}" for name, on in enabled.items()]
    lines.append("vtysh_enable=yes")
    lines.append('zebra_options="  -A 127.0.0.1 -s 90000000"')
    lines += [f'{name}_options="  -A 127.0.0.1"' for name in enabled]
    return "\n".join(lines) + "\n"


def device_files(inv: Inventory, device: str, lab_id: str, fragments: list) -> dict[str, str]:
    """Every file `ipnet deploy` manages on one device, in the order it must be applied."""
    from .assembler import build

    files = {SYSCTL_PATH: sysctl(inv, device), NETPLAN_PATH: netplan(inv, device, lab_id, FULL),
             NFT_PATH: firewall()}
    if inv.device(device).is_router:
        mine = [f for f in fragments if f.device == device]
        pim = any(line.startswith("ip pim") for f in mine for b in f.blocks for line in b.lines)
        files[DAEMONS_PATH] = frr_daemons(inv, device, pim)
        files.update(build(device, mine))
    return files
