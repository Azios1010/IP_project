# 12 — VPN design (conditional)

## Phân loại

- **Confirmed requirement:** chỉ có chữ "VPN" trong mốc 8 điểm.
- **Open questions:** giữa ai với ai; L2 hay L3; có cần mã hóa/xác thực; công nghệ môn học mong đợi.
- **Proposed `[DESIGN DECISION, chờ giảng viên]`:** site-to-site **GRE over IPsec** giữa R1 và R8, nối LAN PC1 với LAN PC3.
- **Alternative:** giữa R2–R7 (VPN giữa hai ISP); MPLS L3VPN chỉ khi môn học yêu cầu.

## So sánh

| | Phức tạp | Phụ thuộc | Mã hóa / xác thực | Routing qua tunnel | Multicast | Overhead |
|---|---|---|---|---|---|---|
| IPIP | thấp | module `ipip` | không | static | không | 20 B |
| GRE | thấp | module `ip_gre` | không | có | có | 24 B |
| IPsec site-to-site | vừa–cao | ESP + IKE hoặc manual `ip xfrm` | có | policy-based, khó | không trực tiếp | ~50–70 B |
| **GRE over IPsec** | vừa | cả hai | có | có | có | ~75–100 B |
| WireGuard | thấp | module + tools (chưa chắc có trên 20.04) | có | có | không | ~60 B |
| MPLS L3VPN | cao | MPLS, MP-BGP, VRF | không (tách logic) | — | phức tạp | label |

**GRE đơn thuần không phải VPN bảo mật**: ai bắt gói cũng đọc được.

## Thiết kế đề xuất

| Mục | Giá trị |
|---|---|
| Endpoint | R1 10.1.255.1, R8 10.3.255.8 (loopback) |
| Overlay | 172.16.0.0/30: R1 .1, R8 .2, interface `gre-vpn` |
| Routing | static: R1 → 10.3.1.0/24 qua tunnel; R8 → 10.1.1.0/24 qua tunnel |
| IPsec | transport mode, protect GRE (IP proto 47) giữa hai loopback |
| Key | strongSwan PSK nếu cài được; nếu không, manual `ip xfrm`. Key sinh local, **không vào Git** |
| MTU | tunnel 1400, clamp TCP MSS |

**Không đệ quy:** endpoint 10.3.255.8 được tới bằng default/BGP (underlay); static qua tunnel chỉ cho 10.3.1.0/24, không bao giờ chứa địa chỉ endpoint.

## Packet walkthrough

PC1 → R1: khớp 10.3.1.0/24 dev `gre-vpn` → bọc GRE → ESP → outer 10.1.255.1→10.3.255.8 → R2 (theo policy peering/transit) → ... → R8 giải mã, gỡ GRE → PC3. PC2↔PC4 không đổi.

## Modular

Bật/tắt bằng SC-VPN: thêm/gỡ tunnel, SA và static route; baseline routing không đổi. **Tắt VPN trong phép đo QoS** (classifier theo IP trong sẽ không thấy gói đã mã hóa). PIM không chạy trên tunnel.

## Verification, lỗi, kiến thức

TC-VPN-01: `ip -d tunnel show`, ping overlay. TC-VPN-02: capture L03 có giới hạn số gói, thấy ESP thay vì ICMP rõ. TC-VPN-03: tắt VPN, LAN1↔LAN3 vẫn thông.

| Lỗi | Nguyên nhân |
|---|---|
| Ping overlay được, LAN không | thiếu static hoặc forwarding |
| Gói nhỏ được, lớn mất | MTU |
| Không giải mã | SPI/key lệch hai đầu |

Cần hiểu: tunneling vs encryption; underlay vs overlay; transport vs tunnel mode; recursive routing.
