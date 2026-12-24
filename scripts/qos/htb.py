"""Render the lab's shared FIFO control and per-flow HTB traffic classes."""


def setup(inventory, interface, mode):
    service = inventory.services
    capacity = int(service["qos_capacity_mbit"])
    rows = inventory.qos_classes
    parent = f"tc class add dev {interface} parent"
    commands = [f"if tc qdisc show dev {interface} | grep -q 'qdisc htb 1: root'; then "
                f"tc qdisc del dev {interface} root; fi",
                f"tc qdisc replace dev {interface} root handle 1: htb default 60",
                f"{parent} 1: classid 1:1 htb rate {capacity}mbit ceil {capacity}mbit"]
    chosen = list(rows)
    if mode == "fifo":
        control = next(row for row in rows if row["flow"] == "control")
        chosen = [control, {"class_id": "1:60", "rate_mbit": str(capacity - int(control['rate_mbit'])),
                            "ceil_mbit": str(capacity), "prio": "1",
                            "queue_limit_pkts": service["qos_base_data_queue_pkts"]}]
    for row in chosen:
        class_id = row["class_id"]
        commands.append(f"{parent} 1:1 classid {class_id} htb rate {row['rate_mbit']}mbit "
                        f"ceil {row['ceil_mbit']}mbit prio {row['prio']}")
        commands.append(f"tc qdisc add dev {interface} parent {class_id} pfifo limit {row['queue_limit_pkts']}")
    filters = [("arp", "match u32 0 0"), *(('ip', f'match ip protocol {protocol} 0xff') for protocol in (89, 103, 2)),
               ("ip", "match ip protocol 6 0xff match ip sport 179 0xffff"),
               ("ip", "match ip protocol 6 0xff match ip dport 179 0xffff"),
               ("ip", "match ip tos 0xc0 0xfc")]
    entries = [(protocol, match, "1:10") for protocol, match in filters]
    if mode == "htb":
        entries += [("ip", f"match ip protocol 17 0xff match ip src {row['src_ip']}/32 "
                     f"match ip dst {row['dst_ip']}/32 match ip dport {row['dst_port']} 0xffff",
                     row["class_id"]) for row in rows if row["flow"].startswith("F")]
    for priority, (protocol, match, target) in enumerate(entries, start=10):
        commands.append(f"tc filter add dev {interface} protocol {protocol} parent 1: pref {priority} "
                        f"u32 {match} flowid {target}")
    return "set -eu\n" + "\n".join(commands) + "\n"
