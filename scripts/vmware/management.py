"""VMware maps the shared inventory's management slot to one host-only VMnet1 NIC."""

import ipaddress
import json
import re

from scripts.deployment import render
from scripts.deployment.inventory import REPO_ROOT


def host_interface():
    path = REPO_ROOT / ".local" / "vmware-inventory.json"
    spec = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
    host = ipaddress.IPv4Interface(spec.get("vmnet1_host", "192.168.30.1/24"))
    if host.network.prefixlen != 24 or host.ip in (host.network.network_address, host.network.broadcast_address):
        raise ValueError("vmnet1_host must be a usable IPv4 address with /24")
    return host


def address(inventory, node, host):
    suffix = int(inventory.device(node).mgmt_ip.rsplit(".", 1)[1])
    ip = host.network[suffix]
    if ip == host.ip:
        raise ValueError(f"{node} overlaps with the VMnet1 host")
    return ip


def netplan(text, inventory, node, host):
    network = json.loads(text)
    nic = network["network"]["ethernets"]["mgmt0"]
    nic["addresses"] = [f"{address(inventory, node, host)}/24"]
    return json.dumps(network, indent=2) + "\n"


def firewall(host):
    return render.firewall().replace(render.HOST_IP, str(host.ip))


def remove_legacy_nic(original, index, mac):
    """Only retire the known extra SSH adapter. Never remove a user's custom NIC."""
    prefix = rf"ethernet{index}\."
    entries = re.findall(rf'(?im)^{prefix}(\w+)\s*=\s*"([^"\r\n]*)"', original)
    if not entries:
        return original
    values = {key.lower(): value.lower() for key, value in entries}
    required = {"virtualdev": "vmxnet3", "connectiontype": "custom", "vnet": "vmnet1",
                "addresstype": "static", "address": mac.lower()}
    if len(values) != len(entries) or not required.items() <= values.items():
        raise ValueError(f"Unknown Network Adapter {index + 1}, refusing to remove it")
    return re.sub(rf"(?im)^{prefix}[^\n]*\n?", "", original)


def hostonly_nic(prefix, mac):
    values = {"present": "TRUE", "virtualDev": "e1000", "connectionType": "custom",
              "vnet": "VMnet1", "startConnected": "TRUE", "addressType": "static", "address": mac}
    return [f'{prefix}.{key} = "{value}"' for key, value in values.items()]
