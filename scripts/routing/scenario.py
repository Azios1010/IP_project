"""A17-A18: apply a peering scenario to a running lab (route-maps, neighbor shutdown, L04 cable)."""
from __future__ import annotations

from dataclasses import dataclass, field

from scripts.deployment.executor import Executor
from scripts.deployment.inventory import Inventory

from .frr import PeeringState, address_on, load_policy, names, peering_state


class ScenarioError(Exception):
    pass


@dataclass
class State:
    scenario_id: str
    vtysh: dict = field(default_factory=dict)     # router -> argv
    cables: list = field(default_factory=list)    # (router, slot, "on"|"off")
    applied: bool = False


class ScenarioController:
    def __init__(self, inventory: Inventory, executor: Executor | None = None, set_link=None,
                 policy: dict | None = None):
        """set_link(device, slot, "on"|"off") changes the virtual cable (VirtualBox)."""
        self.inv = inventory
        self.executor = executor
        self.set_link = set_link
        self.policy = policy or load_policy()

    def plan(self, scenario_id: str) -> State:
        if scenario_id not in self.inv.scenarios:
            raise ScenarioError(f"unknown scenario {scenario_id}")
        target = peering_state(self.inv, scenario_id)
        state = State(scenario_id)
        peering_link = self.policy["peering_link"]
        for router in ("R2", "R7"):
            state.vtysh[router] = self._vtysh(router, target)
            slot = next(i.slot for i in self.inv.interfaces_of(router) if i.link_id == peering_link)
            state.cables.append((router, slot, "off" if target.link_down else "on"))
        return state

    def _vtysh(self, router: str, target: PeeringState) -> list[str]:
        device = self.inv.device(router)
        commands = ["configure terminal"]
        address = ""
        for neighbor in self.policy["ebgp"][router]:
            preference = target.local_pref[router][neighbor["relation"]]
            commands += [f"route-map {names(router, neighbor['peer'])['rm_in']} permit 10",
                         f"set local-preference {preference}", "exit"]
            if neighbor["relation"] == "peer":
                address = address_on(self.inv, neighbor["peer"], neighbor["link"])
        shutdown = f"neighbor {address} shutdown"
        commands += [f"router bgp {device.asn}",
                     shutdown if target.peer_shutdown else f"no {shutdown}",
                     "end", "clear bgp ipv4 unicast * soft in"]
        argv = ["sudo", "vtysh"]
        for command in commands:
            argv += ["-c", command]
        return argv

    def apply(self, scenario_id: str, dry_run: bool = False) -> State:
        state = self.plan(scenario_id)
        if dry_run:
            return state
        if self.executor is None or self.set_link is None:
            raise ScenarioError("an executor and a cable controller are required to apply")
        for router, argv in state.vtysh.items():
            result = self.executor.run(router, argv)
            if not result.ok:
                raise ScenarioError(f"{router}: {result.stderr.strip() or result.stdout.strip()}")
        for router, slot, value in state.cables:
            self.set_link(router, slot, value)
        state.applied = True
        return state
