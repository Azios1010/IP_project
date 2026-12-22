"""GRE-over-ESP configuration for the two lab gateways."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Gateway:
    node: str
    endpoint: str
    peer: str
    overlay: str
    remote_lan: str

    def ipsec_config(self):
        return f"""conn ipnet-gre
    keyexchange=ikev2
    type=transport
    authby=psk
    left={self.endpoint}
    leftid={self.endpoint}
    leftprotoport=gre
    right={self.peer}
    rightid={self.peer}
    rightprotoport=gre
    ike=aes256-sha256-modp2048!
    esp=aes256-sha256!
    mobike=no
    keyingtries=1
    auto=add
"""

    def overlay_up(self):
        return f"""set -eu
if ! ip tunnel show gre-vpn 2>/dev/null | grep -q 'remote {self.peer} local {self.endpoint}'; then
    ip tunnel add gre-vpn mode gre local {self.endpoint} remote {self.peer} ttl 64
fi
ip link set gre-vpn mtu 1400 up
ip address replace {self.overlay}/30 dev gre-vpn
ip route replace {self.remote_lan} dev gre-vpn
iptables -t mangle -C FORWARD -o gre-vpn -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu 2>/dev/null ||
    iptables -t mangle -A FORWARD -o gre-vpn -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu
"""

    def guards(self, remove=False):
        rules = []
        for chain, direction, source, target in (("OUTPUT", "out", self.endpoint, self.peer),
                                                 ("INPUT", "in", self.peer, self.endpoint)):
            rule = (f"{chain} -s {source} -d {target} -p gre -m policy --dir {direction} "
                    "--pol none -m comment --comment ipnet-gre-guard -j DROP")
            if remove:
                rules.append(f"iptables -D {rule} 2>/dev/null || true")
            else:
                rules.append(f"iptables -C {rule} 2>/dev/null || iptables -I {rule}")
        return "\n".join(rules)

    def overlay_down(self):
        return f"""ip route del {self.remote_lan} dev gre-vpn 2>/dev/null || true
if ip tunnel show gre-vpn 2>/dev/null | grep -q 'remote {self.peer} local {self.endpoint}'; then
    ip tunnel del gre-vpn
fi
iptables -t mangle -D FORWARD -o gre-vpn -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu 2>/dev/null || true
"""


def gateways(inventory):
    a = inventory.services["vpn_endpoint_a"]
    b = inventory.services["vpn_endpoint_b"]
    overlay = inventory.services["vpn_overlay"].rsplit(".", 1)[0]
    return (Gateway("R1", a, b, overlay + ".1", inventory.links["L12"].subnet),
            Gateway("R8", b, a, overlay + ".2", inventory.links["L10"].subnet))
