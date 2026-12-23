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
from scripts.vmware import baseline as vm, management, multicast


def vmx_with_hostonly(original, inventory, node):
    if re.search(r'(?m)^checkpoint\.vmState = "[^"\r\n]+"', original):
        raise vm.BaselineError(f"{node} is suspended. Resume before migrating.")
    slot = inventory.interface(node, "mgmt0").slot
    mac = vm.vm_mac(inventory, node, slot)
    prefix = f"ethernet{slot - 1}"
    fields = re.findall(rf'(?im)^{prefix}\.(\w+)\s*=\s*"([^"\r\n]*)"', original)
    nic = {k.lower(): v.lower() for k, v in fields}
    if (nic.get("address") != mac or nic.get("addresstype") != "static"
            or nic.get("present") != "true" or len(nic) != len(fields)):
        raise vm.BaselineError(f"{node}: expected lab mgmt0 in Network Adapter {slot}")
    last = max(item.slot for item in inventory.interfaces_of(node))
    wired = management.remove_legacy_nic(original, last, vm.vm_mac(inventory, node, last + 1))
    if nic.get("connectiontype") == "custom" and nic.get("vnet") == "vmnet1":
        return wired, mac
    if nic.get("connectiontype") != "pvn" or nic.get("pvnid") != vm.segment_id("ipn-MGMT"):
        raise vm.BaselineError(f"{node}: unexpected management network")
    # Keep the original mgmt0 MAC, PCI slot, NIC model and all data adapters.
    wired = re.sub(rf'(?im)^{prefix}\.connectionType\s*=.*$', f'{prefix}.connectionType = "custom"', wired)
    wired = re.sub(rf'(?im)^{prefix}\.pvnID\s*=.*$', f'{prefix}.vnet = "VMnet1"', wired)
    return wired, mac


def guest_config(node, mac, config, firewall, host, public_key):
    key = shlex.quote(f'from="{host.ip}" {public_key}')
    return f"""set -eu
test "$(hostname)" = {shlex.quote(node)}
test "$(cat /sys/class/net/mgmt0/address)" = {shlex.quote(mac)}
command -v sshd >/dev/null
umask 077
backup=$(mktemp -d /var/backups/ipnet-vmnet1.XXXXXX)
cp -p /etc/netplan/50-ipnet.yaml /etc/nftables.conf "$backup/"
for file in /etc/netplan/60-ipnet-hostssh.yaml /etc/ipnet-hostssh.nft /etc/systemd/system/ipnet-hostssh.service; do
    if [ -f "$file" ]; then cp -p "$file" "$backup/"; fi
done
printf '%s' {shlex.quote(config)} > "$backup/new.yaml"
printf '%s' {shlex.quote(firewall)} > "$backup/new.nft"
nft -c -f "$backup/new.nft"
install -m 600 "$backup/new.yaml" /etc/netplan/50-ipnet.yaml
rm -f /etc/netplan/60-ipnet-hostssh.yaml
if ! netplan generate; then
    cp -p "$backup/50-ipnet.yaml" /etc/netplan/
    if [ -f "$backup/60-ipnet-hostssh.yaml" ]; then cp -p "$backup/60-ipnet-hostssh.yaml" /etc/netplan/; fi
    exit 1
fi
install -m 644 "$backup/new.nft" /etc/nftables.conf
if [ -f /etc/systemd/system/ipnet-hostssh.service ]; then
    systemctl disable ipnet-hostssh.service
    rm -f /etc/systemd/system/ipnet-hostssh.service /etc/ipnet-hostssh.nft
    systemctl daemon-reload
fi
systemctl enable nftables.service ssh.service
echo "Backup $backup"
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
    _, mac = vmx_with_hostonly(original, inventory, node)
    if path not in vm.running_paths():
        vm.must("start", path, "nogui")
    vm.wait_tools(path, auth, timeout=210)
    old_config = vm.guest(path, auth, "cat /etc/netplan/50-ipnet.yaml", root=True)
    config = management.netplan(old_config, inventory, node, host)
    if json.loads(config)["network"]["ethernets"]["mgmt0"]["match"]["macaddress"].lower() != mac:
        raise vm.BaselineError(f"{node}: unexpected mgmt0 MAC in netplan")
    prepare, install_key = guest_config(node, mac, config, management.firewall(host), host, key)
    vm.guest(path, auth, install_key)
    print(f"{node}: " + vm.guest(path, auth, prepare, root=True).strip().splitlines()[-1], flush=True)
    # Apply at boot. Never expose the new IP on both interfaces, even transiently.
    vm.must("stop", path, "soft", timeout=150)
    if path in vm.running_paths() or any(path.parent.glob("*.vmx.lck")):
        raise vm.BaselineError(f"{node} must be powered off before wiring VMnet1")
    previous = path.read_bytes()
    wired, mac = vmx_with_hostonly(previous.decode("utf-8-sig"), inventory, node)
    if wired != previous.decode("utf-8-sig"):
        backup = vm.LOCAL / "vmnet1-backup" / f"{node}-{time.time_ns()}.vmx"
        backup.parent.mkdir(exist_ok=True)
        backup.write_bytes(previous)
        staged = path.with_suffix(".hostssh-tmp")
        staged.write_bytes(wired.encode("utf-8"))
        staged.replace(path)
        print(f"{node}: backup {backup.name}, mgmt0 -> VMnet1", flush=True)
    vm.must("start", path, "nogui")
    vm.wait_tools(path, auth, timeout=210)
    result = vm.guest(path, auth, f"""set -eu
test ! -e /sys/class/net/hostssh0
test "$(ip -o -4 addr show dev mgmt0 | awk '{{print $4}}')" = "{address}/24"
test -z "$(ip -4 route show default dev mgmt0)"
nft list table inet ipnet_mgmt | grep -F 'ip saddr {host.ip} tcp dport 22 accept' >/dev/null
cat /etc/ssh/ssh_host_ed25519_key.pub
""", root=True)
    if not result.startswith("ssh-ed25519 "):
        raise vm.BaselineError(f"{node}: SSH host key missing")
    return " ".join(result.split()[:2])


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
    parser.add_argument("--host", default=management.host_interface(), type=ipaddress.IPv4Interface,
                        help="VMnet1 IPv4 with /24 prefix")
    parser.add_argument("--public-key", type=Path, default=Path.home() / ".ssh" / "id_ed25519.pub")
    parser.add_argument("nodes", nargs="*", help="Project VM names. Defaults to all 14.")
    args = parser.parse_intermixed_args()
    inventory, paths = load_inventory(), multicast.paths()
    nodes = args.nodes or list(multicast.ORDER)
    if len(set(nodes)) != len(nodes) or any(node not in paths for node in nodes):
        parser.error("Select unique project VM names")
    if args.host != management.host_interface():
        parser.error("Set vmnet1_host in .local/vmware-inventory.json to match --host first")
    targets = {n: management.address(inventory, n, args.host) for n in inventory.devices}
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
    except (vm.BaselineError, ValueError) as error:
        raise SystemExit(str(error)) from None
