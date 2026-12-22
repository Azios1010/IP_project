"""Measure the four configured UDP flows with equal-capacity FIFO and HTB queues."""

from __future__ import annotations

import argparse
import csv
import ctypes
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shlex
import statistics
import tempfile
import time
import uuid

from scripts.deployment.inventory import REPO_ROOT, load_inventory
from scripts.qos.htb import setup
from scripts.vmware import baseline as vm, multicast, peering


RUNTIME = REPO_ROOT / ".runtime" / "qos"
PEER_SEND_BUFFER = 1048576
SCHEDULER = """import os, sys, time
start, out, limit = float(sys.argv[1]), sys.argv[2], sys.argv[3]
with open(out, 'wb', buffering=0) as log:
    os.dup2(log.fileno(), 1)
    os.dup2(log.fileno(), 2)
    time.sleep(max(0, start - time.time()))
    os.execv('/usr/bin/timeout', ['timeout', limit, '/usr/bin/stdbuf', '-oL', '-eL', '/usr/bin/iperf', *sys.argv[4:]])
"""


class Iperf:
    def __init__(self, path, auth, args, start=0, timeout=125):
        self.path, self.auth = path, auth
        self.log = f"/tmp/ipnet-qos-{uuid.uuid4().hex}.csv"
        # The timeout process includes a unique label as argv[0], exposing only this test to cleanup.
        script = SCHEDULER.replace("['timeout', limit", f"[{self.log!r}, limit")
        vm.must("runProgramInGuest", path, "-noWait", "/usr/bin/python3", "-c", script,
                str(start), self.log, str(timeout), *args, auth=auth)

    def read(self):
        with tempfile.TemporaryDirectory(prefix="ipnet-iperf-") as folder:
            output = Path(folder) / "result.csv"
            vm.must("copyFileFromGuestToHost", self.path, self.log, output, auth=self.auth)
            return output.read_text(encoding="utf-8", errors="replace")

    def close(self):
        vm.vmrun("runProgramInGuest", self.path, "/usr/bin/pkill", "-TERM", "-f", "--",
                 f"^{self.log} [0-9]+ /usr/bin/stdbuf ", auth=self.auth, timeout=15)
        vm.vmrun("runProgramInGuest", self.path, "/bin/rm", "-f", self.log,
                 auth=self.auth, timeout=15)


def parse_csv(text, start, finish, receiver):
    rows = []
    for row in csv.reader(text.splitlines()):
        if len(row) < (13 if receiver else 9):
            continue
        try:
            begin, end = map(float, row[6].strip().split("-"))
            if end <= begin:
                continue
            data = {"begin": begin, "end": end, "bytes": int(row[7]), "bps": float(row[8])}
            if receiver:
                data.update(jitter=float(row[9]), lost=int(row[10]), packets=int(row[11]))
            rows.append(data)
        except ValueError:
            continue
    window = [row for row in rows if row["begin"] >= start - .1 and row["end"] <= finish + .25
              and row["end"] - row["begin"] <= 5.25]
    if not window:
        raise vm.BaselineError(f"iperf emitted no usable intervals\n{text[-2000:]}")
    seconds = sum(row["end"] - row["begin"] for row in window)
    result = {"seconds": seconds, "mbit": 8 * sum(row["bytes"] for row in window) / seconds / 1e6}
    if receiver:
        packets = sum(row["packets"] for row in window)
        lost = sum(row["lost"] for row in window)
        result.update(packets=packets, lost=lost, loss_pct=100 * lost / max(packets, 1),
                      jitter_ms=statistics.mean(row["jitter"] for row in window))
    return result


def system_cpu():
    idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))
    if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
        raise OSError("GetSystemTimes failed")
    return idle.value, kernel.value + user.value


def wait_with_cpu(start, end):
    time.sleep(max(0, start - time.time()))
    samples = []
    previous_idle, previous_total = system_cpu()
    while time.time() < end:
        time.sleep(max(0, min(5, end - time.time())))
        idle, total = system_cpu()
        if total > previous_total:
            samples.append(100 * (1 - ((idle - previous_idle) / (total - previous_total))))
        previous_idle, previous_total = idle, total
    return samples


def counters(path, auth, interface, start, finish):
    collector = f"""import json, subprocess, time
start, finish = {start}, {finish}
interval = 5
records = []
target = start
while True:
    time.sleep(max(0, target - time.time()))
    sample = {{'time': time.time()}}
    sample['class_text'] = subprocess.check_output(['tc', '-s', 'class', 'show', 'dev', '{interface}'], text=True)
    sample['link'] = json.loads(subprocess.check_output(['ip', '-j', '-s', 'link', 'show', 'dev', '{interface}'], text=True))
    def show(command):
        return subprocess.check_output(['vtysh', '-c', command], text=True)
    bgp = json.loads(show('show bgp ipv4 unicast summary json'))
    sample['bgp'] = {{peer: [data.get(key) for key in ('state', 'connectionsEstablished', 'connectionsDropped')]
                     for peer, data in bgp.get('ipv4Unicast', bgp)['peers'].items()}}
    sample['pim'] = [line.split()[:2] for line in show('show ip pim neighbor').splitlines()[1:] if line.strip()]
    if '{interface}' == 'to-r5':
        ospf = json.loads(show('show ip ospf neighbor json'))
        sample['ospf'] = {{peer: [item['state'] for item in data] for peer, data in ospf['neighbors'].items()}}
    with open('/proc/stat') as f:
        sample['cpu'] = list(map(int, f.readline().split()[1:]))
    records.append(sample)
    if target >= finish:
        break
    target = min(target + interval, finish)
print(json.dumps(records))
"""
    text = vm.guest(path, auth, "/usr/bin/python3 - <<'IPNET_COUNTERS'\n" + collector + "IPNET_COUNTERS\n",
                    root=True, timeout=max(60, int(finish - time.time()) + 35))
    samples = json.loads(text)
    for sample in samples:
        classes = []
        for section in re.split(r"(?m)^class ", sample.pop("class_text"))[1:]:
            handle = section.split()[1]
            amounts = re.search(r"Sent (\d+) bytes (\d+) pkt \(dropped (\d+)", section)
            backlog = re.search(r"backlog ([\d.]+)([kKmMbB]+)", section)
            if amounts is None or backlog is None:
                raise vm.BaselineError(f"Cannot parse tc stats for {handle}")
            bytes_sent, packets, drops = map(int, amounts.groups())
            factor = {"b": 1, "kb": 1024, "mb": 1024 ** 2}[backlog[2].lower()]
            classes.append({"handle": handle, "bytes": bytes_sent, "packets": packets,
                            "drops": drops, "backlog": round(float(backlog[1]) * factor)})
        sample["class"] = classes
    return samples


def stable_neighbors(samples, interface):
    first = samples[0]
    peers, pim = first['bgp'], first['pim']
    tier1 = interface == 'to-r5'
    if len(peers) != (3 if tier1 else 2) or any(data[0] != 'Established' for data in peers.values()):
        return False
    if len(pim) != (2 if tier1 else 3):
        return False
    ospf = first.get('ospf', {})
    if tier1 and (len(ospf) != 1 or not all(state.startswith('Full/') for states in ospf.values() for state in states)):
        return False
    return all(sample['bgp'] == peers and sample['pim'] == pim and sample.get('ospf', {}) == ospf for sample in samples)


def measure(inventory, machines, auth, flows, offered, shape, mode, warm, seconds, send_buffer=None):
    devices = []
    duration = warm + seconds
    payload = inventory.services["qos_udp_payload_bytes"]
    servers = {}
    clients = {}
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            def listen(flow):
                key = flow["flow"]
                args = ["-s", "-u", "-B", flow["dst_ip"], "-p", flow["dst_port"], "-l", payload, "-i", "5", "-y", "C"]
                job = Iperf(machines[flow["dst_device"]], auth, args, timeout=duration + 70)
                servers[key] = job
                devices.append(job)

            list(pool.map(listen, flows))
            start = time.time() + 10
            begin, finish = start + warm, start + duration

            def transmit(flow):
                key = flow["flow"]
                args = ["-c", flow["dst_ip"], "-u", "-B", flow["src_ip"], "-p", flow["dst_port"],
                        "-l", payload, "-b", f"{offered[key]}m", "-t", str(duration), "-i", "5", "-y", "C"]
                if send_buffer is not None and flow["src_device"] == shape[0]:
                    args += ["-w", str(send_buffer)]
                job = Iperf(machines[flow["src_device"]], auth, args, start=start, timeout=duration + 30)
                clients[key] = job
                devices.append(job)

            list(pool.map(transmit, flows))
            if mode != "none":
                telemetry = pool.submit(counters, machines[shape[0]], auth, shape[1], begin, finish)
            cpu = wait_with_cpu(begin, finish)
            time.sleep(2)
            samples = telemetry.result() if mode != "none" else []

            def evaluate(flow):
                key = flow["flow"]
                server = servers[key].read()
                client = clients[key].read()
                return key, {"sent": parse_csv(client, warm, duration, receiver=False),
                             "received": parse_csv(server, warm, duration, receiver=True),
                             "client_csv": client, "server_csv": server}

            results = dict(pool.map(evaluate, flows))
        return {"flows": results, "host_cpu": cpu, "samples": samples}
    finally:
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda job: job.close(), devices))


def summarize(inventory, run, mode, profile, seconds, contenders):
    capacity = float(inventory.services["qos_capacity_mbit"])
    samples = run["samples"]
    start, end = samples[0], samples[-1]
    elapsed = end["time"] - start["time"]

    def by_handle(sample):
        return {value["handle"]: value for value in sample["class"] if "handle" in value}

    initial, final = by_handle(start), by_handle(end)
    rate = {name: (stat.get("bytes", 0) - initial.get(name, {}).get("bytes", 0)) * 8 / elapsed / 1e6
            for name, stat in final.items()}
    drops = final.get("1:1", {}).get("drops", 0) - initial.get("1:1", {}).get("drops", 0)
    if not drops:
        drops = sum(value.get("drops", 0) - initial.get(key, {}).get("drops", 0)
                    for key, value in final.items() if key not in {"1:1", "1:0"})
    backlog = max(value.get("backlog", 0) for sample in samples for value in sample["class"])
    metrics = run["flows"]
    offered = sum(metrics[key]["sent"]["mbit"] for key in contenders)
    lost = sum(metrics[key]["received"]["lost"] for key in contenders)
    utilization = max(run["host_cpu"], default=100)
    counter = lambda s: s["link"][0].get("stats64", s["link"][0].get("stats", {})).get("tx", {}).get("dropped", 0)
    nic_drops = counter(end) - counter(start)
    cpu_delta = [b - a for a, b in zip(start["cpu"], end["cpu"])]
    softirq = 100 * cpu_delta[6] / max(sum(cpu_delta[:8]), 1)
    valid = {"offered": offered >= 1.3 * capacity, "egress": rate.get("1:1", 0) >= .9 * capacity,
             "drops_backlog": drops > 0 and backlog > 0, "receiver_loss": lost > 0,
             "duration": all(value["received"]["seconds"] >= .9 * seconds for value in metrics.values()),
             "cpu": utilization < 85 and softirq < 85, "nic": nic_drops == 0}
    good = {key: round(metrics[key]["received"]["mbit"], 3) for key in metrics}
    loss = {key: round(metrics[key]["received"]["loss_pct"], 3) for key in metrics}
    achieved = all(good[key] >= 5.70 and loss[key] <= 2 for key in ("F1", "F2")) if profile == "A" else all(
        good[key] >= 6.47 and (mode != "htb" or rate.get(classid, 0) >= 6.65)
        for key, classid in (("F1", "1:20"), ("F2", "1:30")))
    return {"valid": valid, "meets_threshold": achieved, "goodput_mbit": good, "loss_pct": loss,
            "class_mbit": rate, "offered_mbit": offered, "drops": drops, "backlog_bytes": backlog,
            "host_cpu_max_pct": utilization, "router_softirq_pct": softirq, "nic_tx_drops": nic_drops}


def clear(machines, auth, node, interface):
    body = f"tc qdisc show dev {interface} | grep -q 'qdisc htb 1: root' && tc qdisc del dev {interface} root || true"
    vm.guest(machines[node], auth, body, root=True)


def check(inventory, machines, auth, path, repeats, warm, seconds, resume=False, profiles=("A", "B")):
    shape, name, contenders = (("R4", "to-r5"), "SC-P2", ("F1", "F2", "F3", "F4")) if path == "tier1" else (
        ("R2", "to-r7"), "SC-P1", ("F1", "F2", "F3"))
    router, interface = shape
    flows = [row for row in inventory.qos_classes if row["flow"].startswith("F")]
    capacity = float(inventory.services["qos_capacity_mbit"])
    is_full_run = repeats >= 5 and warm == 10 and seconds == 60
    output = RUNTIME / (f"{path}-live.json" if is_full_run else f"{path}-preview.json")
    RUNTIME.mkdir(parents=True, exist_ok=True)
    report = {"mode": "live", "utc": datetime.now(timezone.utc).isoformat(), "routing": name,
              "egress": f"{router}/{interface}", "status": "RUNNING", "measure_seconds": seconds,
              "warmup_seconds": warm, "repeats": repeats, "profiles": list(profiles), "runs": []}
    send_buffer = PEER_SEND_BUFFER if path == "peer" else None
    original_wmem = None
    report["local_sender_socket_bytes"] = send_buffer
    if resume:
        previous = json.loads(output.read_text(encoding="utf-8"))
        previous.setdefault("profiles", ["A", "B"])
        for field in ("routing", "egress", "measure_seconds", "warmup_seconds", "repeats", "profiles",
                      "local_sender_socket_bytes"):
            if previous.get(field) != report[field]:
                raise vm.BaselineError(f"Saved experiment has different {field}")
        report.update(previous)
        report.pop("reason", None)
        report["status"] = "RUNNING"

    def save():
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    def trial(index, profile, mode):
        offered = {row["flow"]: int(row["offered_" + profile.lower() + "_mbit"]) for row in flows}
        vm.guest(machines[router], auth, setup(inventory, interface, mode), root=True)
        result = measure(inventory, machines, auth, flows, offered, shape, mode, warm, seconds, send_buffer)
        summary = summarize(inventory, result, mode, profile, seconds, contenders)
        peering.settle(inventory, machines, auth, name)
        summary["valid"]["neighbors"] = stable_neighbors(result['samples'], interface)
        summary["valid"]["ping"] = bool(vm.guest(machines["PC1"], auth, "ping -c 2 -W 2 10.3.1.10"))
        report["runs"].append({"run": index, "profile": profile, "queue": mode,
                               "summary": summary, "measurement": result})
        save()
        good = summary["goodput_mbit"]
        failed = [key for key, value in summary["valid"].items() if not value]
        print(f"{path} #{index} {profile}/{mode}: F1={good['F1']:.2f}, F2={good['F2']:.2f} Mbit/s; "
              + (f"invalid: {', '.join(failed)}" if failed else "valid"), flush=True)

    try:
        peering.scenario(inventory, machines, auth, name)
        if "gre-vpn" in vm.guest(machines["R1"], auth, "ip route get 10.3.1.10"):
            raise vm.BaselineError("Turn off the lab VPN before measuring QoS")
        clear(machines, auth, *shape)
        if send_buffer is not None:
            original_wmem = int(vm.guest(machines[router], auth, "sysctl -n net.core.wmem_max", root=True))
            # The local UDP sender can block on queued socket memory before the egress FIFO fills.
            vm.guest(machines[router], auth, f"sysctl -w net.core.wmem_max={max(original_wmem, send_buffer)}", root=True)
        capacity_warm = 30 if path == "peer" else 10
        ceiling = report.get("capacity_probe") or measure(
            inventory, machines, auth, flows[:1], {"F1": int(capacity * 4)}, shape, "none", capacity_warm, 15)
        report["capacity_probe"] = ceiling
        report["capacity_probe_warmup"] = capacity_warm
        probe = ceiling["flows"]["F1"]["received"]["mbit"]
        print(f"TC-QOS-01 unshaped PC1-to-PC3: {probe:.2f} Mbit/s", flush=True)
        if probe < 3 * capacity:
            raise vm.BaselineError("Unshaped capacity below three times the configured bottleneck")
        low = report.get("low_load")
        if low is None:
            vm.guest(machines[router], auth, setup(inventory, interface, "htb"), root=True)
            low = measure(inventory, machines, auth, flows, {row["flow"]: 2 for row in flows}, shape, "htb", 10, 15,
                          send_buffer)
        report["low_load"] = low
        test_classes = {row["class_id"] for row in flows if row["flow"] in contenders}
        stats = {i["handle"]: i for i in low["samples"][-1]["class"]}
        if any(stats.get(c, {}).get("packets", 0) < 1 for c in test_classes) or stats.get("1:10", {}).get("packets", 0) < 1:
            raise vm.BaselineError(f"TC-QOS-09 class filters did not receive packets: {list(stats)}")
        if any(v["received"]["loss_pct"] > .1 for v in low["flows"].values()):
            raise vm.BaselineError("TC-QOS-02 observed loss even below capacity")
        print("PASS TC-QOS-02 / TC-QOS-09 four flows below capacity, classification and control counters verified", flush=True)
        save()
        completed = {(run["run"], run["profile"], run["queue"]) for run in report["runs"]}
        for index in range(1, repeats + 1):
            for profile in profiles:
                for mode in ("fifo", "htb"):
                    if (index, profile, mode) not in completed:
                        trial(index, profile, mode)
        if repeats >= 5:
            for profile in profiles:
                for mode in ("fifo", "htb"):
                    for index in range(repeats + 1, repeats + 4):
                        group = [run for run in report["runs"] if run["queue"] == mode and run["profile"] == profile]
                        if sum(all(run["summary"]["valid"].values()) for run in group) >= repeats:
                            break
                        if not any(run["run"] == index for run in group):
                            trial(index, profile, mode)
        htb = [run for run in report["runs"] if run["queue"] == "htb"]
        fifo = [run for run in report["runs"] if run["queue"] == "fifo" and all(run["summary"]["valid"].values())]
        minimum_passes = all(sum(run["profile"] == profile and run["queue"] == mode
                                 and all(run["summary"]["valid"].values()) for run in report["runs"]) >= 5
                             for profile in profiles for mode in ("fifo", "htb"))
        htbs_fail = any(all(run["summary"]["valid"].values()) and not run["summary"]["meets_threshold"] for run in htb)
        fifo_match = any(run["summary"]["meets_threshold"] for run in fifo)
        report["status"] = "FAIL" if htbs_fail else "PASS" if minimum_passes else "INCONCLUSIVE"
        if {run["profile"] for run in fifo} != set(profiles):
            report["comparison"] = "insufficient valid FIFO runs"
        elif fifo_match:
            report["comparison"] = "FIFO also meets a threshold in valid runs"
        else:
            report["comparison"] = "FIFO and HTB differ"
        print(f"QoS {path}: {report['status']} ({report['comparison']})", flush=True)
    except vm.BaselineError as error:
        report["status"] = "ERROR"
        report["reason"] = str(error)
        raise
    finally:
        try:
            clear(machines, auth, *shape)
            peering.scenario(inventory, machines, auth, "SC-P0")
        finally:
            try:
                if original_wmem is not None:
                    vm.guest(machines[router], auth, f"sysctl -w net.core.wmem_max={original_wmem}", root=True)
            finally:
                save()
    return report["status"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--path", choices=("tier1", "peer"), default="tier1")
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--warmup", type=int, default=10)
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--profile", choices=("A", "B"), action="append",
                        help="Limit the experiment to the selected offered-load profile(s)")
    args = parser.parse_args()
    if args.repeats < 1 or args.warmup < 0 or args.warmup % 5 or args.seconds < 10 or args.seconds % 5:
        parser.error("Choose a positive repeat count, 5-second-aligned warmup and at least 10 measured seconds")
    result = check(load_inventory(), multicast.paths(), vm.credentials(), args.path, args.repeats, args.warmup,
                   args.seconds, args.resume, tuple(dict.fromkeys(args.profile or ("A", "B"))))
    return result == "FAIL"


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except vm.BaselineError as error:
        raise SystemExit(str(error)) from None
