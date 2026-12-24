"""Activate and verify the lab's GRE-over-IPsec VPN using strongSwan."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import re
import secrets
import shlex
import time

from scripts.deployment.inventory import REPO_ROOT, load_inventory
from scripts.vpn.gre_ipsec import gateways
from scripts.vmware import baseline as vm, multicast, peering


RUNTIME = REPO_ROOT / ".runtime" / "vpn"


def configure(inventory, machines, auth):
    key_file = vm.LOCAL / "vpn-psk.txt"
    if not key_file.is_file():
        key_file.write_text(secrets.token_hex(32) + "\n", encoding="ascii")
    shared = key_file.read_text(encoding="ascii").strip()
    a, b = gateways(inventory)
    psk = f'{a.endpoint} {b.endpoint} : PSK 0x{shared}\n'

    def install(node):
        body = f"""set -eu
install -d -m 755 /etc/ipsec.d
install -d -m 700 /var/backups/ipnet-vpn
cp -np /etc/ipsec.conf /etc/ipsec.secrets /var/backups/ipnet-vpn/
umask 077
printf '%s' {shlex.quote(node.ipsec_config())} > /etc/ipsec.d/ipnet-gre.conf
printf '%s' {shlex.quote(psk)} > /etc/ipsec.d/ipnet-gre.secrets
for extension in conf secrets; do
    entry="include /etc/ipsec.d/ipnet-gre.$extension"
    file="/etc/ipsec.$extension"
    if ! grep -Fxq "include /etc/ipsec.d/*.$extension" "$file" && ! grep -Fxq "$entry" "$file"; then
        printf '\\n%s\\n' "$entry" >> "$file"
    fi
done
systemctl start strongswan-starter
ipsec rereadsecrets
ipsec reload
{node.guards()}
"""
        vm.guest(machines[node.node], auth, body, root=True, timeout=80)

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(install, (a, b)))


def up(inventory, machines, auth):
    configure(inventory, machines, auth)
    vm.guest(machines["R1"], auth,
             "ipsec status ipnet-gre | grep -q INSTALLED || ipsec up ipnet-gre", root=True, timeout=85)
    for endpoint in gateways(inventory):
        vm.guest(machines[endpoint.node], auth, endpoint.overlay_up(), root=True)
    print("VPN active: IKEv2/ESP transport protects GRE between R1 and R8", flush=True)


def down(inventory, machines, auth):
    endpoints = gateways(inventory)
    for node in endpoints:
        vm.guest(machines[node.node], auth, node.overlay_down(), root=True)
    for node in endpoints:
        body = "ipsec down ipnet-gre >/dev/null 2>&1 || true\n" + node.guards(remove=True)
        vm.guest(machines[node.node], auth, body, root=True)


def status(machines, auth):
    return vm.guest(machines["R1"], auth,
                    "ipsec status ipnet-gre; ip -d tunnel show gre-vpn; "
                    "ip xfrm policy; ip -s xfrm state list nokeys; "
                    "iptables -S | grep -F ipnet-gre-guard || true", root=True)


def capture(machines, auth, interface, expression, sender, capture_count=8):
    command = (f"timeout 19 tcpdump -n -l -s 160 -A -c {capture_count} -i "
               f"{shlex.quote(interface)} {shlex.quote(expression)} 2>&1; true")
    with ThreadPoolExecutor(max_workers=2) as pool:
        task = pool.submit(vm.guest, machines["R2"], auth, command, root=True)
        time.sleep(6)
        sender()
        return task.result()


def check(inventory, machines, auth):
    report = {"mode": "live", "utc": datetime.now(timezone.utc).isoformat(), "status": "ERROR"}
    pc1 = inventory.interface("PC1", "data0").ipv4
    pc3 = inventory.interface("PC3", "data0").ipv4
    a, b = gateways(inventory)
    marker = b"IPNETVPNDEMO"
    filter_all = (f"((host {a.endpoint} and host {b.endpoint}) and (ip proto 50 or ip proto 47)) "
                  f"or (host {pc1} and host {pc3})")

    def ping():
        report["ping_pc1"] = vm.guest(machines["PC1"], auth,
                                      f"ping -c 10 -i .35 -W 2 -p {marker.hex()} {pc3}", root=True)

    def byte_counter(value):
        return sum(map(int, re.findall(r"(\d+)\(bytes\),\s*\d+\(packets\)", value)))

    try:
        peering.scenario(inventory, machines, auth, "SC-P1")
        up(inventory, machines, auth)
        routes = vm.guest(machines["R1"], auth,
                          f"ip route get {b.endpoint}; ip route get {pc3}; ip -d tunnel show gre-vpn", root=True)
        report["R1 routes"] = routes
        reverse_routes = vm.guest(machines["R8"], auth,
                                  f"ip route get {a.endpoint}; ip route get {pc1}", root=True)
        report["R8 routes"] = reverse_routes
        before = status(machines, auth)
        report["XFRM before"] = before
        if ("dev gre-vpn" not in routes or "dev gre-vpn" not in reverse_routes
                or "proto gre" not in before or "mode transport" not in before or "level use" in before
                or before.count("ipnet-gre-guard") != 2):
            raise vm.BaselineError("Missing overlay routes or required XFRM policy")
        report["TC-VPN-01"] = vm.guest(machines["PC3"], auth, f"ping -c 3 -W 2 {pc1}")
        for name, interface in (("SC-P1", "to-r7"), ("SC-P2", "to-r4")):
            peering.scenario(inventory, machines, auth, name)
            output = capture(machines, auth, interface, filter_all, ping)
            report[f"capture {name} {interface}"] = output
            if not re.search(r"ESP\(spi=", output) or marker.decode() in output or re.search(r"\bGREv?0?\b", output):
                raise vm.BaselineError(f"{name} capture lacks ESP or contains clear payload\n{output}")
            if re.search(rf"{re.escape(pc1)}\s*>\s*{re.escape(pc3)}", output):
                raise vm.BaselineError(f"{name} capture contains inner addresses in clear")
            print(f"PASS {'TC-VPN-02' if name == 'SC-P1' else 'TC-VPN-04'} ESP on R2/{interface}", flush=True)
        after = status(machines, auth)
        report["XFRM after"] = after
        if byte_counter(after) <= byte_counter(before):
            raise vm.BaselineError("XFRM byte counters did not increase")
        print(f"PASS TC-VPN-01 GRE overlay and ESP bytes {byte_counter(before)} -> {byte_counter(after)}", flush=True)
        down(inventory, machines, auth)
        clear = capture(machines, auth, "to-r4", f"icmp and host {pc1} and host {pc3}", ping)
        report["VPN off capture"] = clear
        current = vm.guest(machines["R1"], auth,
                           f"ip route get {pc3}; ip xfrm state list nokeys", root=True)
        report["VPN off state"] = current
        if "ICMP echo request" not in clear or "gre-vpn" in current or "proto esp" in current:
            raise vm.BaselineError("VPN teardown left state or did not restore unicast")
        print("PASS TC-VPN-03 normal routing and clear ICMP restored", flush=True)
        report["status"] = "PASS"
    except vm.BaselineError as error:
        report["reason"] = str(error)
        raise
    finally:
        try:
            down(inventory, machines, auth)
            peering.scenario(inventory, machines, auth, "SC-P0")
        finally:
            RUNTIME.mkdir(parents=True, exist_ok=True)
            (RUNTIME / "live-check.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("up", "down", "check", "status"))
    parser.add_argument("--underlay", choices=("peering", "transit"), default="peering")
    args = parser.parse_args()
    inventory, machines, auth = load_inventory(), multicast.paths(), vm.credentials()
    if args.action == "status":
        print(status(machines, auth))
    elif args.action == "up":
        peering.scenario(inventory, machines, auth, "SC-P1" if args.underlay == "peering" else "SC-P2")
        up(inventory, machines, auth)
    elif args.action == "down":
        down(inventory, machines, auth)
    else:
        check(inventory, machines, auth)


if __name__ == "__main__":
    try:
        main()
    except vm.BaselineError as exc:
        raise SystemExit(str(exc)) from None
