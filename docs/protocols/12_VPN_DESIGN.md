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

## Đường đi và điểm capture

Điểm capture theo **forwarding path của underlay**, không cố định.

| Scenario | Đường outer R1→R8 | Capture chính | Quan sát mong đợi |
|---|---|---|---|
| SC-VPN-PEER | L01 **L04** L08 | L04 (`to-r7` trên R2) | chỉ ESP giữa 10.1.255.1 và 10.3.255.8 |
| SC-VPN-TRANSIT | L01 **L03 L05** L06 L07 L08 | L03 (`to-r4` trên R2) hoặc L05 | như trên |
| VPN tắt | theo policy hiện hành | link đầu tiên trên path thực (xem route trước) | gói ICMP/UDP rõ, địa chỉ 10.1.1.10 ↔ 10.3.1.10 |

## Evidence cần đủ cả bộ

| Bằng chứng | Chứng minh |
|---|---|
| `ip route get` outer và inner trên R1, R8 | underlay đi đúng scenario; inner đi `gre-vpn` |
| `ip -d tunnel show` | endpoint tunnel |
| `ip xfrm policy` (mức `require`) và `ip xfrm state -s` trước/sau | có SA, byte counter tăng khi ping |
| Capture trên path: có ESP (proto 50), **không** có GRE (47) hay địa chỉ inner | traffic được mã hóa |
| Ping PC1↔PC3 với payload nhận dạng, payload không xuất hiện trong capture | end-to-end |

"Không thấy ICMP" một mình **không** chứng minh mã hóa (có thể capture sai link hoặc traffic không đi). Policy `require` để mất SA thì gói bị drop thay vì đi rõ.

## Modular

Bật/tắt bằng SC-VPN-PEER / SC-VPN-TRANSIT: thêm/gỡ tunnel, SA và static route; baseline routing không đổi. **Tắt VPN trong phép đo QoS** (classifier theo IP trong không thấy gói đã mã hóa). PIM không chạy trên tunnel; RPF multicast dùng 10.2/16 nên không bị ảnh hưởng.

## Lỗi và kiến thức

| Lỗi | Nguyên nhân |
|---|---|
| Ping overlay được, LAN không | thiếu static hoặc forwarding |
| Gói nhỏ được, lớn mất | MTU |
| Không giải mã | SPI/key lệch hai đầu |

Test: TC-VPN-01..04 ([18](../18_TEST_PLAN.md)). Cần hiểu: tunneling vs encryption; underlay vs overlay; transport vs tunnel mode; recursive routing.
