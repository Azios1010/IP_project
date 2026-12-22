"""Minimal sender and ASM receiver for the lab's UDP TV demonstration."""

import argparse
import itertools
import socket
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("send", "receive"))
    parser.add_argument("address", help="IPv4 address of the local data interface")
    parser.add_argument("--group", required=True)
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--ttl", type=int, default=16)
    parser.add_argument("--duration", type=float, help="Site-local test duration in seconds")
    parser.add_argument("--run-id", help="Identifies a process launched by the VMware tests")
    args = parser.parse_args()
    deadline = time.monotonic() + (args.duration if args.duration is not None else float("inf"))
    address = socket.inet_aton(args.address)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        if args.role == "send":
            sock.bind((args.address, 0))
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, address)
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, args.ttl)
            for sequence in itertools.count(1):
                if time.monotonic() >= deadline:
                    break
                sock.sendto(f"TV seq={sequence}".encode(), (args.group, args.port))
                print(f"source={args.address} seq={sequence}", flush=True)
                time.sleep(1)
        else:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("", args.port))
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                            socket.inet_aton(args.group) + address)
            sock.settimeout(1)
            print(f"JOIN {args.group} on {args.address}", flush=True)
            while time.monotonic() < deadline:
                try:
                    message, (source, _) = sock.recvfrom(2048)
                except socket.timeout:
                    continue
                print(time.strftime("%H:%M:%S"), f"source={source}",
                      message.decode(errors="replace"), flush=True)


if __name__ == "__main__":
    main()
