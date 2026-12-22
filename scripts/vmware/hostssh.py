"""Give the VMware lab guests SSH access from the Windows host through VMnet1."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import ipaddress
import json
from pathlib import Path
import re
import shlex
import subprocess
import time

from scripts.deployment.inventory import load_inventory
from scripts.vmware import baseline as vm, multicast


def addresses(inventory, host):
    return {
        node: ipaddress.IPv4Address(int(host.network.network_address) + int(device.mgmt_ip.rsplit(".", 1)[1]))
        for node, device in inventory.devices.items()
    }


def vmx_with_hostonly(original, inventory, node):
    if re.search(r'(?m)^checkpoint\.vmState = "[^"\r\n]+"', original):
        raise vm.BaselineError(f"{node} is suspended")
    slot = max(item.slot for item in inventory.interfaces_of(node)) + 1
    mac = vm.vm_mac(inventory, node, slot)
    prefix = f"ethernet{slot - 1}"
    values = {"present": "TRUE", "virtualDev": "vmxnet3", "connectionType": "custom",
              "vnet": "VMnet1", "startConnected": "TRUE", "addressType": "static", "address": mac}
    if re.search(rf"(?im)^{prefix}\.", original):
        installed = {key: value for key, value in
                     re.findall(rf'(?im)^{prefix}\.(\w+)\s*=\s*"([^"\r\n]*)"', original)}
        if not all(installed.get(key, "").lower() == value.lower() for key, value in values.items()):
            raise vm.BaselineError(f"{node} already uses Network Adapter {slot}")
        return original, mac
    return original.rstrip() + "\n" + "\n".join(
        f'{prefix}.{key} = "{value}"' for key, value in values.items()) + "\n", mac


def guest_config(host, address, mac, public_key):
    config = json.dumps({"network": {"version": 2, "ethernets": {"hostssh0": {
        "match": {"macaddress": mac}, "set-name": "hostssh0",
        "addresses": [f"{address}/{host.network.prefixlen}"], "optional": True,
        "dhcp4": False, "dhcp6": False, "link-local": []}}}}, indent=2)
    firewall = f"""table inet ipnet_hostssh
delete table inet ipnet_hostssh
table inet ipnet_hostssh {{
    chain input {{
        type filter hook input priority 0; policy accept;
        iifname "hostssh0" ip saddr {host.ip} tcp dport 22 accept
        iifname "hostssh0" drop
    }}
    chain forward {{
        type filter hook forward priority 0; policy accept;
        iifname "hostssh0" drop
        oifname "hostssh0" drop
    }}
}}
"""
    service = """[Unit]
Description=IP lab Windows host-only SSH firewall
After=nftables.service
Before=ssh.service

[Service]
Type=oneshot
ExecStart=/usr/sbin/nft -f /etc/ipnet-hostssh.nft
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
"""
    key = shlex.quote(f'from="{host.ip}" {public_key}')
    return f"""set -eu
command -v sshd >/dev/null
command -v nft >/dev/null
umask 077
printf '%s\\n' {shlex.quote(config)} > /etc/netplan/60-ipnet-hostssh.yaml
chmod 600 /etc/netplan/60-ipnet-hostssh.yaml
printf '%s' {shlex.quote(firewall)} > /etc/ipnet-hostssh.nft
nft -c -f /etc/ipnet-hostssh.nft
printf '%s' {shlex.quote(service)} > /etc/systemd/system/ipnet-hostssh.service
systemctl daemon-reload
systemctl enable ipnet-hostssh.service
systemctl restart ipnet-hostssh.service
netplan generate
netplan apply
systemctl enable --now ssh.service
""", f"""set -eu
umask 077
mkdir -p ~/.ssh
touch ~/.ssh/authorized_keys
chmod 700 ~/.ssh
chmod 600 ~/.ssh/authorized_keys
grep -Fxq {key} ~/.ssh/authorized_keys || printf '%s\\n' {key} >> ~/.ssh/authorized_keys
"""


def setup_node(inventory, node, path, auth, host, address, key):
    original = path.read_text(encoding="utf-8-sig")
    wired, mac = vmx_with_hostonly(original, inventory, node)
    running = path in vm.running_paths()
    if wired != original:
        if running:
            vm.must("stop", path, "soft", timeout=140)
            running = False
        if path in vm.running_paths() or any(path.parent.glob("*.vmx.lck")):
            raise vm.BaselineError(f"{node} must be powered off before wiring VMnet1")
        original_bytes = path.read_bytes()
        wired, mac = vmx_with_hostonly(original_bytes.decode("utf-8-sig"), inventory, node)
        backup = vm.LOCAL / "hostssh-backup" / f"{node}.vmx"
        backup.parent.mkdir(exist_ok=True)
        if not backup.exists():
            backup.write_bytes(original_bytes)
        staged = path.with_suffix(".hostssh-tmp")
        staged.write_bytes(wired.encode("utf-8"))
        staged.replace(path)
    if not running:
        try:
            vm.must("start", path, "nogui")
        except vm.BaselineError:
            if wired != original:
                path.write_bytes(original_bytes)
            raise
    vm.wait_tools(path, auth, timeout=210)
    config, install_key = guest_config(host, address, mac, key)
    vm.guest(path, auth, config, root=True)
    vm.guest(path, auth, install_key)
    output = vm.guest(path, auth, "ip -br -4 addr show dev hostssh0\n"
                                   "cat /etc/ssh/ssh_host_ed25519_key.pub", root=True)
    status, host_key = output.strip().splitlines()
    if str(address) not in status or not host_key.startswith("ssh-ed25519 "):
        raise vm.BaselineError(f"{node}: expected host-only address or SSH host key missing")
    print(f"{node}: SSH configured at {address}", flush=True)
    return " ".join(host_key.split()[:2])


def verify(node, address, host_key, username, private_key, known_hosts):
    host = str(address)
    # Pin the host key read through VMware Tools before connecting over the network.
    found = subprocess.run(["ssh-keygen", "-F", host, "-f", str(known_hosts)], capture_output=True, text=True)
    entries = [line.split()[1:3] for line in found.stdout.splitlines() if line and not line.startswith("#")]
    if entries and host_key.split() not in entries:
        raise vm.BaselineError(f"{node}: SSH host key differs from the entry for {host} in {known_hosts}")
    if not entries:
        with known_hosts.open("a", encoding="ascii") as output:
            output.write(f"\n{host} {host_key}\n")
    command = ["ssh", "-i", str(private_key), "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
               "-o", "ConnectTimeout=5", "-o", "StrictHostKeyChecking=yes", "-o", "HostKeyAlgorithms=ssh-ed25519",
               "-o", f"UserKnownHostsFile={known_hosts.as_posix()}", f"{username}@{host}", "hostname"]
    for attempt in range(3):
        check = subprocess.run(command, capture_output=True, text=True, timeout=15)
        if "Connection timed out" not in check.stderr and "Connection refused" not in check.stderr:
            break
        if attempt < 2:
            time.sleep(2)
    if check.returncode or check.stdout.strip().lower() != node.lower():
        raise vm.BaselineError(f"{node}: SSH verification failed: {check.stderr.strip() or check.stdout.strip()}")
    print(f"PASS ssh {username}@{host} -> {check.stdout.strip()}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "apply"))
    parser.add_argument("--host", required=True, type=ipaddress.IPv4Interface, help="VMnet1 IPv4 with /24 prefix")
    parser.add_argument("--public-key", type=Path, default=Path.home() / ".ssh" / "id_ed25519.pub")
    parser.add_argument("nodes", nargs="*", help="Project VM names. Defaults to all 14.")
    args = parser.parse_intermixed_args()
    inventory, paths = load_inventory(), multicast.paths()
    nodes = args.nodes or list(multicast.ORDER)
    if len(set(nodes)) != len(nodes) or any(node not in paths for node in nodes):
        parser.error("Select unique project VM names")
    if args.host.network.prefixlen != 24:
        parser.error("VMnet1 must use a /24")
    targets = addresses(inventory, args.host)
    if args.host.ip in (args.host.network.network_address, args.host.network.broadcast_address, *targets.values()):
        parser.error("The VMnet1 address overlaps with a guest or reserved address")
    for node in nodes:
        vmx_with_hostonly(paths[node].read_text(encoding="utf-8-sig"), inventory, node)
        print(f"{node}: {targets[node]} via VMnet1", flush=True)
    if args.action == "plan":
        return
    pubkey = args.public_key.read_text(encoding="utf-8").split()
    if len(pubkey) < 2 or pubkey[0] != "ssh-ed25519":
        parser.error("Supply a Windows Ed25519 public key")
    auth = vm.credentials()
    private = args.public_key.with_suffix("")
    known_hosts = Path.home() / ".ssh" / "known_hosts"
    def prepare(node):
        return setup_node(inventory, node, paths[node], auth, args.host, targets[node], " ".join(pubkey[:2]))
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {node: pool.submit(prepare, node) for node in nodes}
        failures = []
        for node, job in jobs.items():
            try:
                verify(node, targets[node], job.result(), auth[1], private, known_hosts)
            except (vm.BaselineError, OSError, subprocess.TimeoutExpired) as error:
                failures.append(f"{node}: {error}")
    if failures:
        raise vm.BaselineError("\n".join(failures))


if __name__ == "__main__":
    try:
        main()
    except vm.BaselineError as error:
        raise SystemExit(str(error)) from None
