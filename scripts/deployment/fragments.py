"""Fragment format shared with Member B (SHARED_CONTRACT section 3).

A fragment is a list of blocks (context, lines). Context "" means global configuration.
Nested contexts are joined with " / ", e.g. "router bgp 65010 / address-family ipv4 unicast".

JSON form, for fragments produced outside this package:
  {"schema_version": 1, "owner": "B", "layer": 60, "device": "R1",
   "blocks": [{"context": "interface lan0", "lines": ["ip pim", "ip igmp"]}]}
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

BASE, INTERFACE, IGP, BGP, POLICY, PIM, VPN = 10, 20, 30, 40, 50, 60, 70
LAYERS = (BASE, INTERFACE, IGP, BGP, POLICY, PIM, VPN)


class FragmentError(Exception):
    pass


@dataclass(frozen=True)
class Block:
    context: str
    lines: tuple[str, ...]


@dataclass(frozen=True)
class Fragment:
    device: str
    layer: int
    owner: str
    blocks: tuple[Block, ...]


def fragment(device: str, layer: int, blocks: list[tuple[str, list[str]]], owner: str = "A") -> Fragment:
    return Fragment(device, layer, owner, tuple(Block(c, tuple(lines)) for c, lines in blocks))


def from_dict(data: dict) -> Fragment:
    try:
        if data["schema_version"] != 1:
            raise FragmentError(f"unsupported schema_version {data['schema_version']}")
        return fragment(data["device"], int(data["layer"]),
                        [(b["context"], list(b["lines"])) for b in data["blocks"]], data["owner"])
    except (KeyError, TypeError, ValueError) as exc:
        raise FragmentError(f"malformed fragment: {exc!r}") from None


def load_directory(path: Path | str) -> list[Fragment]:
    result = []
    for file in sorted(Path(path).glob("*.json")):
        try:
            result.append(from_dict(json.loads(file.read_text(encoding="utf-8"))))
        except (json.JSONDecodeError, FragmentError) as exc:
            raise FragmentError(f"{file.name}: {exc}") from None
    return result
