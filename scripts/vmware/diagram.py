"""Build the VMware deployment diagram from topology CSVs on Windows (Pillow)."""

import ipaddress
from math import hypot
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from scripts.deployment.inventory import REPO_ROOT as root, load_inventory
from scripts.vmware import management


def draw():
    inventory = load_inventory()
    host = management.host_interface()

    def ssh_cidr(name):
        return f"{management.address(inventory, name, host)}/24"

    profiles = inventory.tv_profiles.values()
    services = inventory.services
    img = Image.new("RGB", (3420, 2400), "#f6f8fc")
    d = ImageDraw.Draw(img)
    font_path = Path("C:/Windows/Fonts")
    fonts = {}

    def font(size, bold=False, mono=False):
        key = (size, bold, mono)
        if key not in fonts:
            name = "consola.ttf" if mono else "segoeuib.ttf" if bold else "segoeui.ttf"
            fonts[key] = ImageFont.truetype(str(font_path / name), size)
        return fonts[key]

    ink = "#162238"
    dim = "#46566e"
    purple = "#7554b2"
    teal = "#067c84"
    blue = "#356aaf"
    green = "#216953"
    gold = "#a16213"

    def label(point, name, size=30, color=ink, *, bold=False, anchor="lt", mono=False):
        d.text(point, name, font=font(size, bold, mono), fill=color, anchor=anchor)

    def box(bounds, fill, outline, radius=26, width=3):
        d.rounded_rectangle(bounds, radius, fill=fill, outline=outline, width=width)

    def wire(points, color, width=8, dashed=False):
        if not dashed:
            d.line(points, color, width, joint="curve")
            return
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            length = hypot(x1 - x0, y1 - y0)
            for start in range(0, int(length), 32):
                end = min(length, start + 19)
                d.line([(x0 + (x1-x0)*t/length, y0 + (y1-y0)*t/length) for t in (start, end)], color, width)

    def pill(x, y, name, color, size=28):
        f = font(size, True)
        w = int(f.getlength(name)) + 32
        box((x-w//2, y-25, x+w//2, y+25), "#ffffff", color, 21, 2)
        label((x, y-1), name, size, color, bold=True, anchor="mm")

    label((81, 56), "SƠ ĐỒ MẠNG IP", 72, bold=True)
    label((85, 147), "Backbone 3 AS  /  9 router  /  4 LAN người dùng  /  1 nguồn TV", 36, dim)
    pill(2600, 93, "eBGP", purple)
    pill(2791, 93, "Peering L04", teal)
    pill(3085, 93, "Vị trí TV thay thế", gold)
    label((3345, 152), "Địa chỉ IPv4 và cổng trên từng thiết bị", 26, dim, anchor="rt")

    box((571, 224, 2850, 1005), "#eef4ff", "#cadcf6", 38)
    box((72, 1138, 1452, 2181), "#edf6ff", "#c5dbf4", 42)
    box((1968, 1138, 3348, 2181), "#edf9f3", "#b8dfcb", 42)
    label((610, 262), "Tier 1", 52, blue, bold=True)
    label((610, 334), "AS 65000  ·  OSPF + iBGP", 32, dim)
    label((108, 1180), "ISP 1", 52, blue, bold=True)
    label((108, 1250), "AS 65010  ·  RIPv2", 32, dim)
    label((3311, 1180), "ISP 2", 52, green, bold=True, anchor="rt")
    label((3311, 1250), "AS 65020  ·  OSPF", 32, dim, anchor="rt")

    position = {"R4": (851,810), "R5": (1710,760), "R6": (2569,810),
                "R2": (810,1346), "R7": (2610,1346),
                "R1": (391,1717), "R3": (1141,1717), "R8": (2279,1717), "R9": (3029,1717),
                "PC1": (391,2057), "PC2": (1141,2057), "PC3": (2279,2057), "PC4": (3029,2057)}

    for n1, n2, id_, direction, xy in (
        ("R4","R5","L05",blue,(1275,760)), ("R5","R6","L06",blue,(2145,760)),
        ("R4","R2","L03 · eBGP",purple,(830,1081)), ("R6","R7","L07 · eBGP",purple,(2595,1081)),
        ("R2","R7","L04 · Peering",teal,(1710,1346)),
        ("R2","R1","L01",blue,(532,1530)), ("R2","R3","L02",blue,(1040,1530)),
        ("R7","R8","L08",green,(2368,1530)), ("R7","R9","L09",green,(2888,1530)),
        ("R1","PC1","L10",blue,(391,1908)), ("R3","PC2","L11",blue,(1141,1908)),
        ("R8","PC3","L12",green,(2279,1908)), ("R9","PC4","L13",green,(3029,1908)),
    ):
        wire([position[n1], position[n2]], direction, dashed=id_.startswith("L04"))
        pill(*xy, id_, direction)

    tvrect = (1228, 267, 2192, 532)
    wire([(1710, 532), (1710, 650)], gold)
    wire([(1228, 429), (851, 429), (851, 680)], gold, dashed=True)
    wire([(2192, 429), (2569, 429), (2569, 680)], gold, dashed=True)
    pill(1710, 563, "L14 · mặc định", gold, 25)
    pill(1050, 429, "L15 · TV ở R4", gold, 25)
    pill(2370, 429, "L16 · TV ở R6", gold, 25)
    box(tvrect, "white", "#e3be87")
    label((1256, 291), "TV", 42, gold, bold=True)
    label((1360, 308), f"Nhóm {services['mcast_group_tv']}  ·  UDP {services['mcast_udp_port']}", 27, dim)
    tvlines = [f'{r["profile_id"]:<11} {r["ipv4"]}/{r["prefix_len"]}   GW {r["gateway"]}' for r in profiles]
    tvlines.append(f'SSH         {ssh_cidr("TV")}')
    for i, line in enumerate(tvlines):
        label((1256, 350 + 32*i), line, 25, mono=True)

    for name, (x, y) in position.items():
        device = inventory.device(name)
        router = device.is_router
        accent = blue if device.as_name != "ISP2" else green
        items = []
        if router:
            for item in inventory.interfaces_of(name):
                if item.link_id != "MGMT":
                    items.append((item.name, item.cidr))
            items.append(("lo", inventory.loopbacks[name]))
        else:
            data = inventory.interface(name, "data0")
            items.append(("data0", data.cidr))
            items.append(("GW", data.gateway))
        items.append(("SSH", ssh_cidr(name)))
        w, h = 484, (278 if router else 178)
        left, top = x-w//2, y-h//2
        box((left, top, x+w//2, y+h//2), "#ffffff", accent, 25, 3)
        label((left+23, top+17), name, 42, accent, bold=True)
        if name == "R5":
            label((left+w-25, top+29), "RP multicast", 25, dim, anchor="rt")
        d.line((left+21, top+69, left+w-21, top+69), "#dce4ed", 2)
        for j, (port, addr) in enumerate(items):
            yy = top + 80 + j * 30
            label((left+23, yy), port, 25, dim, mono=True)
            label((left+172, yy), addr, 25, mono=True)

    box((72, 2215, 3348, 2349), "#ffffff", "#d4dce8", 28)
    label((106, 2240), "QUẢN TRỊ", 27, teal, bold=True)
    label((106, 2286), f"Windows VMnet1 {host} → SSH trên từng VM", 29)
    label((1250, 2240), "VPN R1 ↔ R8", 27, purple, bold=True)
    vpn = ipaddress.ip_network(services["vpn_overlay"])
    label((1250, 2286), f"GRE qua ESP · {vpn[1]}/{vpn.prefixlen} ↔ {vpn[2]}/{vpn.prefixlen} khi bật", 29)
    label((2430, 2240), "L04 VÀ TV", 27, gold, bold=True)
    label((2430, 2286), "L04 tùy kịch bản · TV nối một LAN mỗi lần", 29)

    img.save(root / "docs/architecture/SO_DO_MANG_IP.png", optimize=True, dpi=(250, 250))


if __name__ == "__main__":
    draw()
