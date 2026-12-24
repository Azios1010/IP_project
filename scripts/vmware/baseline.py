"""Deploy and verify the SC-P0 topology on the project's VMware guests."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import getpass
import io
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tarfile
import tempfile
import time
import uuid

from scripts.deployment.inventory import REPO_ROOT, load_inventory
from scripts.deployment.render import device_files, mac_address
from scripts.deployment.validate import validate
from scripts.routing.frr import address_on, load_policy, routing_fragments
from scripts.vmware import management


LOCAL = REPO_ROOT / ".local"
RUNTIME = REPO_ROOT / ".runtime" / "baseline"
VMRUN = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "VMware/VMware Workstation/vmrun.exe"
PREFERENCES = Path(os.environ.get("APPDATA", ".")) / "VMware/preferences.ini"
STAGE_SCRIPT = Path(__file__).with_name("stage-guest.sh")
LIVE_LINKS = {f"L{i:02}" for i in range(1, 14)} - {"L04"}
PCS = tuple(f"PC{i}" for i in range(1, 5))
START_ORDER = ("R5", "R4", "R6", "R2", "R7", "R1", "R3", "R8", "R9", *PCS)


class BaselineError(RuntimeError):
    pass


def vmrun(*args, auth=(), timeout=120):
    try:
        proc = subprocess.run([str(VMRUN), "-T", "ws", *auth, *map(str, args)],
                              capture_output=True, timeout=timeout, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return 124, f"{args[0]} timed out after {timeout}s"
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def must(*args, auth=(), timeout=120):
    code, message = vmrun(*args, auth=auth, timeout=timeout)
    if code:
        if auth and auth[-1]:
            message = message.replace(auth[-1], "[redacted]")
        raise BaselineError(f"{args[0]}: {message}")
    return message


def vm_paths():
    spec = json.loads((LOCAL / "vmware-inventory.json").read_text(encoding="utf-8"))
    golden = Path(spec["golden_vmx"]).resolve(strict=True)
    result = {}
    for node in START_ORDER:
        path = Path(spec["devices"][node]["vmx"]).resolve(strict=True)
        if path == golden or path.suffix.lower() != ".vmx" or any(p.lower() == "ubuntu" for p in path.parts):
            raise BaselineError(f"Unexpected VM path for {node}")
        if path in result.values():
            raise BaselineError(f"Duplicate VM path for {node}")
        result[node] = path
    return result


def vm_mac(inventory, node, slot):
    index = list(inventory.devices).index(node) + 1
    return f"00:50:56:2d:{index:02x}:{slot:02x}"


def segment_id(name):
    raw = uuid.uuid5(uuid.NAMESPACE_URL, "ipnet-lab/vmware/" + name).hex
    return "-".join(" ".join(raw[i:i + 2] for i in range(begin, end, 2))
                    for begin, end in ((0, 16), (16, 32)))


def segment_ids(inventory):
    return {link.intnet: segment_id(link.intnet) for link in inventory.links.values()}


def wire_preferences(original, segments):
    count = re.search(r'(?m)^pref\.namedPVNs\.count = "(\d+)"', original)
    index = int(count[1]) if count else 0
    additions = []
    for name, identifier in segments.items():
        found = re.search(rf'(?m)^pref\.namedPVNs(\d+)\.name = "{re.escape(name)}"', original)
        if found:
            if f'pref.namedPVNs{found[1]}.pvnID = "{identifier}"' not in original:
                raise BaselineError(f"LAN segment {name} already uses a different identifier")
            continue
        additions.extend((f'pref.namedPVNs{index}.name = "{name}"',
                          f'pref.namedPVNs{index}.pvnID = "{identifier}"'))
        index += 1
    if not additions:
        return original
    count_line = f'pref.namedPVNs.count = "{index}"'
    original = original.replace(count[0], count_line, 1) if count else original + "\n" + count_line + "\n"
    return original.rstrip("\n") + "\n" + "\n".join(additions) + "\n"


def wire_guest(original, inventory, node, segments):
    if re.search(r'(?m)^checkpoint\.vmState = "[^"\r\n]+"', original):
        raise BaselineError(f"{node} is suspended. Resume and shut it down cleanly before wiring.")
    hardware = {"memsize": "512", "mks.enable3d": "FALSE", "svga.vramSize": "16777216",
                "sound.present": "FALSE", "usb.present": "FALSE", "ehci.present": "FALSE",
                "usb_xhci.present": "FALSE"}
    keys = "|".join(map(re.escape, hardware))
    last = max(item.slot for item in inventory.interfaces_of(node))
    original = management.remove_legacy_nic(original, last, vm_mac(inventory, node, last + 1))
    slot_indexes = "|".join(str(interface.slot - 1) for interface in inventory.interfaces_of(node))
    original = re.sub(rf'(?im)^(?:ethernet(?:{slot_indexes})\.[^\n]*|(?:{keys})\s*=[^\n]*)\n?', "", original)
    lines = [f'{name} = "{value}"' for name, value in hardware.items()]
    for interface in inventory.interfaces_of(node):
        prefix = f"ethernet{interface.slot - 1}"
        if interface.link_id == "MGMT":
            lines.extend(management.hostonly_nic(prefix, vm_mac(inventory, node, interface.slot)))
            continue
        segment = interface.intnet
        driver = "vmxnet3" if interface.link_id == "L04" else "e1000"
        values = {"present": "TRUE", "virtualDev": driver, "connectionType": "pvn",
                  "pvnID": segments[segment], "startConnected": "TRUE",
                  "addressType": "static", "address": vm_mac(inventory, node, interface.slot)}
        lines.extend(f'{prefix}.{name} = "{value}"' for name, value in values.items())
    return original.rstrip("\n") + "\n" + "\n".join(lines) + "\n"


def running_paths():
    return {Path(line).resolve() for line in must("list").splitlines()[1:] if line.strip()}


def wire(inventory, paths, selected):
    gui = subprocess.run(["tasklist", "/FI", "IMAGENAME eq vmware.exe", "/NH"],
                         capture_output=True, text=True, check=True)
    if re.search(r"(?im)^vmware\.exe\s", gui.stdout):
        raise BaselineError("Close Workstation before updating its LAN segment preferences")
    running = running_paths()
    segments = segment_ids(inventory)
    changes = [(PREFERENCES, wire_preferences(PREFERENCES.read_text(encoding="utf-8-sig"), segments), "preferences.ini")]
    for node in selected:
        path = paths[node]
        if path in running or any(path.parent.glob("*.lck")):
            raise BaselineError(f"{node} must be powered off")
        old = path.read_text(encoding="utf-8-sig")
        changes.append((path, wire_guest(old, inventory, node, segments), node + ".vmx"))
    backup = LOCAL / "baseline-before-wiring"
    backup.mkdir(exist_ok=True)
    for path, value, name in changes:
        previous = path.read_bytes()
        saved = backup / name
        if not saved.exists():
            saved.write_bytes(previous)
        replacement = value.encode("utf-8")
        if replacement != previous:
            tmp = path.with_name(path.name + ".ipnet-tmp")
            tmp.write_bytes(replacement)
            tmp.replace(path)
    print("Project LAN segments and NICs configured for " + ", ".join(selected))


def credentials():
    path = LOCAL / "vmware-login.txt"
    if path.is_file():
        user, password = path.read_text(encoding="utf-8-sig").splitlines()
    else:
        user = input("VM lab username: ").strip()
        password = getpass.getpass("VM lab password: ")
    if not user or not password:
        raise BaselineError("Provide the account for the lab VMs")
    return ("-gu", user, "-gp", password)


def wait_tools(vmx, auth, timeout=160):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if vmrun("checkToolsState", vmx, timeout=15)[1] in {"running", "installed"}:
            code, _ = vmrun("runProgramInGuest", vmx, "/bin/true", auth=auth, timeout=15)
            if code == 0:
                return
        time.sleep(2)
    raise BaselineError(f"VMware Tools did not become ready for {vmx.stem}")


def guest(vmx, auth, body, *, root=False, bundle=None, timeout=180):
    token = "ipnet-" + uuid.uuid4().hex
    script = f"/tmp/{token}.sh"
    data = f"/tmp/{token}.tar.gz"
    output = f"/tmp/{token}.log"
    with tempfile.TemporaryDirectory(prefix="ipnet-") as directory:
        host = Path(directory)
        script_host = host / "script.sh"
        script_host.write_bytes(body.encode("utf-8"))
        must("copyFileFromHostToGuest", vmx, script_host, script, auth=auth)
        if bundle:
            must("copyFileFromHostToGuest", vmx, bundle, data, auth=auth)
        command = f"/bin/sh {script} {data}"
        if root:
            command = f"printf '%s\\n' {shlex.quote(auth[-1])} | sudo -S -p '' {command}"
        command = f"{command} >{output} 2>&1"
        try:
            status, message = vmrun("runProgramInGuest", vmx, "/bin/sh", "-c", command,
                                    auth=auth, timeout=timeout)
            log = host / "guest.log"
            must("copyFileFromGuestToHost", vmx, output, log, auth=auth)
            result = log.read_text(encoding="utf-8", errors="replace")
            if status:
                raise BaselineError(f"{vmx.stem}: {message}\n{result}".replace(auth[-1], "[redacted]"))
            return result
        finally:
            vmrun("runProgramInGuest", vmx, "/bin/rm", "-f", script, data, output, auth=auth, timeout=20)


def write_bundle(inventory, node, fragments, package_bundle):
    files = device_files(inventory, node, "ipn-lab", fragments)
    netplan = files["/etc/netplan/50-ipnet.yaml"]
    for interface in inventory.interfaces_of(node):
        netplan = netplan.replace(mac_address("ipn-lab", inventory, node, interface.slot),
                                  vm_mac(inventory, node, interface.slot))
    host = management.host_interface()
    files["/etc/netplan/50-ipnet.yaml"] = management.netplan(netplan, inventory, node, host)
    files["/etc/nftables.conf"] = management.firewall(host)
    destination = RUNTIME / f"{node}.tar.gz"
    with tarfile.open(destination, "w:gz") as archive:
        for name, content in files.items():
            encoded = content.encode("utf-8")
            entry = tarfile.TarInfo(name.lstrip("/"))
            entry.size = len(encoded)
            archive.addfile(entry, io.BytesIO(encoded))
        if package_bundle.is_file():
            archive.add(package_bundle, arcname="packages.tar.gz")
    return destination


def stage(inventory, paths, selected, auth):
    packages = RUNTIME / "packages.tar.gz"
    RUNTIME.mkdir(parents=True, exist_ok=True)
    fragments = routing_fragments(inventory, "SC-P0")
    body = STAGE_SCRIPT.read_text(encoding="utf-8")
    # Staging is sequential so guest package managers do not saturate the laptop.
    for node in selected:
        wait_tools(paths[node], auth)
        bundle = write_bundle(inventory, node, fragments, packages)
        record = guest(paths[node], auth, f"IPNET_NODE={shlex.quote(node)}\n" + body,
                       root=True, bundle=bundle, timeout=420)
        print(f"{node}: {record.strip().splitlines()[-1]}", flush=True)


def check_guest(inventory, node, path, auth):
    destination = {n: inventory.interface(n, "data0").ipv4 for n in PCS if n != node}
    commands = {"address": ["ip", "-j", "-4", "addr", "show"]}
    if node in PCS:
        for pc, target in destination.items():
            commands[f"ping:{pc}"] = ["ping", "-I", "data0", "-c", "3", "-W", "2", target]
    for interface in inventory.interfaces_of(node):
        if interface.link_id in LIVE_LINKS:
            commands[f"link:{interface.name}"] = [
                "ping", "-I", interface.name, "-c", "2", "-W", "2", interface.peer_ip]
    if inventory.device(node).is_router:
        commands["route"] = ["vtysh", "-c", "show ip route json"]
        if inventory.device(node).igp == "OSPF":
            commands["ospf"] = ["vtysh", "-c", "show ip ospf neighbor json"]
        if inventory.device(node).bgp_role != "-":
            commands["bgp"] = ["vtysh", "-c", "show bgp ipv4 unicast summary json"]
    if node == "PC1":
        commands["traceroute:PC3"] = ["traceroute", "-I", "-n", "-N", "1", "-z", "100",
                                      "-q", "2", "-w", "2", destination["PC3"]]
    source = ("import json, subprocess\ncommands = " + repr(commands) + "\nresult = {}\n"
              "for name, args in commands.items():\n"
              "    proc = subprocess.run(args, capture_output=True, text=True, timeout=55)\n"
              "    result[name] = [proc.returncode, proc.stdout, proc.stderr]\nprint(json.dumps(result))\n")
    data = guest(path, auth, "/usr/bin/python3 - <<'IPNET_PY'\n" + source + "IPNET_PY\n", root=True)
    return node, json.loads(data)


def check(inventory, paths, auth):
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda node: wait_tools(paths[node], auth), START_ORDER))
    guest(paths["R5"], auth, """for attempt in $(seq 1 30); do
    if ip route show 10.1.0.0/16 proto bgp | grep -q . &&
       ip route show 10.3.0.0/16 proto bgp | grep -q .; then exit 0; fi
    sleep 2
done
echo 'R5 has not learned both ISP aggregates via BGP.'
exit 1
""")
    with ThreadPoolExecutor(max_workers=3) as pool:
        replies = dict(pool.map(lambda node: check_guest(inventory, node, paths[node], auth), START_ORDER))
    assertions = {}
    host = management.host_interface()
    policy = load_policy()
    for node, tests in replies.items():
        links = json.loads(tests["address"][1])
        addresses = {(link["ifname"], address["local"], address["prefixlen"])
                     for link in links for address in link["addr_info"]}
        for interface in inventory.interfaces_of(node):
            if interface.link_id == "MGMT" or interface.link_id in LIVE_LINKS:
                expected = (str(management.address(inventory, node, host))
                            if interface.link_id == "MGMT" else interface.ipv4)
                assertions[f"TC-IP-01 {node}/{interface.name}"] = (
                    interface.name, expected, interface.prefix_len) in addresses
        if node in inventory.loopbacks:
            address, length = inventory.loopbacks[node].split("/")
            assertions[f"TC-IP-01 {node}/lo"] = ("lo", address, int(length)) in addresses
        for name, (code, stdout, _) in tests.items():
            if name.startswith("ping:"):
                assertions[f"TC-E2E-01 {node}->{name[5:]}"] = code == 0 and "3 received" in stdout
            elif name.startswith("link:"):
                assertions[f"TC-IP-02 {node}/{name[5:]}"] = code == 0 and "2 received" in stdout
        if "route" not in tests:
            continue
        own = inventory.device(node)
        routes = json.loads(tests["route"][1])
        protocol = "rip" if own.igp == "RIPv2" else "ospf"
        case = "TC-RIP-01" if protocol == "rip" else "TC-OSPF-01"
        for other in inventory.routers():
            if other.asn == own.asn and other.name != node:
                assertions[f"{case} {node} learns {other.name}"] = any(
                    entry["protocol"] == protocol for entry in routes.get(inventory.loopbacks[other.name], []))
        if "ospf" in tests:
            neighbors = json.loads(tests["ospf"][1]).get("neighbors", {})
            for interface in inventory.interfaces_of(node):
                if interface.routing == "OSPF" and interface.link_id in LIVE_LINKS:
                    peer_loopback = inventory.device(interface.peer_device).loopback
                    assertions[f"TC-OSPF-01 {node}->{interface.peer_device} FULL"] = any(
                        p.get("state", p.get("nbrState", "")).startswith("Full")
                        for p in neighbors.get(peer_loopback, []))
        if node in {"R1", "R3", "R8", "R9"}:
            assertions[f"{case} {node} learns default"] = any(
                route["protocol"] == protocol for route in routes.get("0.0.0.0/0", []))
        if node == "R5":
            for prefix in ("10.1.0.0/16", "10.3.0.0/16"):
                assertions[f"TC-BGP-02 R5 {prefix}"] = any(
                    entry["protocol"] == "bgp" for entry in routes.get(prefix, []))
        if "bgp" not in tests:
            continue
        summary = json.loads(tests["bgp"][1])
        peers = summary.get("ipv4Unicast", summary).get("peers", {})
        established = {ip for ip, peer in peers.items() if peer.get("state") == "Established"}
        expected = {address_on(inventory, p["peer"], p["link"]) for p in policy["ebgp"].get(node, [])
                    if p["link"] in LIVE_LINKS}
        if node in policy["ibgp_mesh"]:
            expected.update(inventory.device(other).loopback for other in policy["ibgp_mesh"] if other != node)
        assertions[f"TC-BGP-01 {node}: {', '.join(sorted(established))}"] = established == expected
    trace_code, trace, _ = replies["PC1"]["traceroute:PC3"]
    trace_target = inventory.interface("PC3", "data0").ipv4
    transit_hops = (address_on(inventory, "R4", "L03"), address_on(inventory, "R5", "L05"),
                    address_on(inventory, "R6", "L06"))
    hops = set(re.findall(r'\b(?:\d{1,3}\.){3}\d{1,3}\b', '\n'.join(trace.splitlines()[1:])))
    assertions["TC-E2E-01 PC1->PC3 traceroute through Tier 1"] = (
        trace_code == 0 and trace_target in hops and set(transit_hops).issubset(hops))
    failed = [name for name, passed in assertions.items() if not passed]
    report = {"scenario": "SC-P0", "mode": "live", "utc": datetime.now(timezone.utc).isoformat(),
              "assertions": assertions, "traceroute_pc1_pc3": trace}
    RUNTIME.mkdir(parents=True, exist_ok=True)
    (RUNTIME / "live-check.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"SC-P0: {len(assertions) - len(failed)}/{len(assertions)} assertions passed")
    print("\n".join(f"FAIL {name}" for name in failed))
    return bool(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("wire", "start", "stop", "stage", "check"))
    parser.add_argument("nodes", nargs="*", metavar="NODE")
    args = parser.parse_args()
    inventory = load_inventory()
    errors = validate(inventory)
    if errors:
        raise BaselineError("\n".join(errors))
    paths = vm_paths()
    selected = tuple(args.nodes) or START_ORDER
    if "TV" in selected and args.action != "check":
        from .multicast import paths as multicast_paths
        paths["TV"] = multicast_paths()["TV"]
    if len(set(selected)) != len(selected) or any(node not in paths for node in selected):
        parser.error("Select unique routers R1–R9, hosts PC1–PC4, or TV")
    if args.action == "wire":
        wire(inventory, paths, selected)
    elif args.action == "start":
        running = running_paths()
        for node in selected:
            if paths[node] not in running:
                must("start", paths[node], "nogui")
            print(f"{node}: powered on", flush=True)
    elif args.action == "stop":
        running = running_paths()
        for node in reversed(selected):
            if paths[node] in running:
                must("stop", paths[node], "soft", timeout=150)
            print(f"{node}: powered off", flush=True)
    elif args.action == "stage":
        stage(inventory, paths, selected, credentials())
    else:
        return check(inventory, paths, credentials())
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BaselineError as error:
        raise SystemExit(str(error)) from None
