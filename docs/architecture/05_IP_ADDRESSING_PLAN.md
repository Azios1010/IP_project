# 05 — IP addressing plan

**Nguồn chuẩn (source of truth) duy nhất cho địa chỉ IP.** [addressing.csv](../../topology/addressing.csv) là bản máy đọc được suy ra từ cùng dữ liệu; nếu lệch thì tài liệu này đúng và CSV phải sửa. `[DESIGN DECISION]`

## Cấu trúc

| Khối | Dùng cho | Ghi nhớ |
|---|---|---|
| 10.1.0.0/16 | ISP1 | octet 2 = 1 |
| 10.2.0.0/16 | Tier 1 | octet 2 = 2 |
| 10.3.0.0/16 | ISP2 | octet 2 = 3 |
| 10.x.255.N/32 | Loopback router RN | |
| 10.x.ab.0/30 | Link nội AS giữa Ra và Rb | 10.1.12.0 = R1–R2 |
| 10.255.ab.0/30 | Link inter-AS / peering | 10.255.27.0 = R2–R7 |
| 10.1.1-2, 10.3.1-2 /24 | LAN Home/Office | router .1, PC .10 |
| 10.2.10-12 /24 | LAN TV (R5 / R4 / R6) | router .1, TV .10 |
| 192.168.56.0/24 | Management (host-only) | xem [08](08_MANAGEMENT_NETWORK.md) |
| 239.1.1.1, 239.1.1.2 | Multicast group TV và group kiểm thử | administratively scoped |
| 172.16.0.0/30 | Overlay VPN (conditional) | R1=.1, R8=.2 |

Trong /30: router số nhỏ nhận .1, số lớn .2.

## Chính sách quảng bá

| Prefix | IGP | BGP |
|---|---|---|
| LAN, link nội AS, loopback | Có | Chỉ dưới dạng aggregate /16 của AS |
| Aggregate 10.1/16, 10.2/16, 10.3/16 | — | Có: R2; R4 và R6; R7 |
| Link inter-AS, peering (10.255/16) | Không | Không |
| Management | Không | Không |
| Overlay VPN | Không | Không (static trên R1, R8) |
| 224.0.0.0/4 | Multicast routing riêng | Không |

Aggregate được giữ trong RIB bằng static route tới `Null0` trên router quảng bá; gói đến địa chỉ không tồn tại trong /16 bị drop, không lặp.

## Địa chỉ đặc biệt

| Mục đích | Địa chỉ |
|---|---|
| RP (PIM-SM static) | 10.2.255.5 (loopback R5) cho 239.0.0.0/8 |
| TV source mặc định | 10.2.10.10; đổi địa chỉ: 10.2.10.20 |
| F1 | 10.1.1.10 → 10.3.1.10 |
| F2 | 10.1.2.10 → 10.3.2.10 |
| F3 | 10.1.255.2 → 10.3.255.7 (loopback, theo BGP policy) |
| F4 | 10.2.255.4 → 10.2.255.6 (loopback, theo OSPF) |

F3 **không** dùng địa chỉ trên L04: nếu dùng 10.255.27.x thì luôn đi thẳng, không phụ thuộc policy.

## Bảng interface

| Device | Interface | Segment | IPv4 | Len | Netmask | Network | Broadcast | Peer | Gateway | Routing | Advertisement |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 | mgmt0 | MGMT | 192.168.56.11 | 24 | 255.255.255.0 | 192.168.56.0 | 192.168.56.255 | 192.168.56.1 | - | none | không quảng bá, không redistribute |
| R1 | to-r2 | L01 | 10.1.12.1 | 30 | 255.255.255.252 | 10.1.12.0 | 10.1.12.3 | 10.1.12.2 | - | RIPv2 | IGP; BGP qua aggregate 10.1.0.0/16 |
| R1 | lan0 | L10 | 10.1.1.1 | 24 | 255.255.255.0 | 10.1.1.0 | 10.1.1.255 | 10.1.1.10 | - | RIPv2 passive | IGP; BGP qua aggregate 10.1.0.0/16 |
| R2 | mgmt0 | MGMT | 192.168.56.12 | 24 | 255.255.255.0 | 192.168.56.0 | 192.168.56.255 | 192.168.56.1 | - | none | không quảng bá, không redistribute |
| R2 | to-r1 | L01 | 10.1.12.2 | 30 | 255.255.255.252 | 10.1.12.0 | 10.1.12.3 | 10.1.12.1 | - | RIPv2 | IGP; BGP qua aggregate 10.1.0.0/16 |
| R2 | to-r3 | L02 | 10.1.23.1 | 30 | 255.255.255.252 | 10.1.23.0 | 10.1.23.3 | 10.1.23.2 | - | RIPv2 | IGP; BGP qua aggregate 10.1.0.0/16 |
| R2 | to-r4 | L03 | 10.255.24.1 | 30 | 255.255.255.252 | 10.255.24.0 | 10.255.24.3 | 10.255.24.2 | - | none | connected only; không IGP, không BGP |
| R2 | to-r7 | L04 | 10.255.27.1 | 30 | 255.255.255.252 | 10.255.27.0 | 10.255.27.3 | 10.255.27.2 | - | none | connected only; không IGP, không BGP |
| R3 | mgmt0 | MGMT | 192.168.56.13 | 24 | 255.255.255.0 | 192.168.56.0 | 192.168.56.255 | 192.168.56.1 | - | none | không quảng bá, không redistribute |
| R3 | to-r2 | L02 | 10.1.23.2 | 30 | 255.255.255.252 | 10.1.23.0 | 10.1.23.3 | 10.1.23.1 | - | RIPv2 | IGP; BGP qua aggregate 10.1.0.0/16 |
| R3 | lan0 | L11 | 10.1.2.1 | 24 | 255.255.255.0 | 10.1.2.0 | 10.1.2.255 | 10.1.2.10 | - | RIPv2 passive | IGP; BGP qua aggregate 10.1.0.0/16 |
| R4 | mgmt0 | MGMT | 192.168.56.14 | 24 | 255.255.255.0 | 192.168.56.0 | 192.168.56.255 | 192.168.56.1 | - | none | không quảng bá, không redistribute |
| R4 | to-r2 | L03 | 10.255.24.2 | 30 | 255.255.255.252 | 10.255.24.0 | 10.255.24.3 | 10.255.24.1 | - | none | connected only; không IGP, không BGP |
| R4 | to-r5 | L05 | 10.2.45.1 | 30 | 255.255.255.252 | 10.2.45.0 | 10.2.45.3 | 10.2.45.2 | - | OSPF | IGP; BGP qua aggregate 10.2.0.0/16 |
| R4 | tv0 | L15 | 10.2.11.1 | 24 | 255.255.255.0 | 10.2.11.0 | 10.2.11.255 | 10.2.11.10 | - | OSPF passive | IGP; BGP qua aggregate 10.2.0.0/16 |
| R5 | mgmt0 | MGMT | 192.168.56.15 | 24 | 255.255.255.0 | 192.168.56.0 | 192.168.56.255 | 192.168.56.1 | - | none | không quảng bá, không redistribute |
| R5 | to-r4 | L05 | 10.2.45.2 | 30 | 255.255.255.252 | 10.2.45.0 | 10.2.45.3 | 10.2.45.1 | - | OSPF | IGP; BGP qua aggregate 10.2.0.0/16 |
| R5 | to-r6 | L06 | 10.2.56.1 | 30 | 255.255.255.252 | 10.2.56.0 | 10.2.56.3 | 10.2.56.2 | - | OSPF | IGP; BGP qua aggregate 10.2.0.0/16 |
| R5 | tv0 | L14 | 10.2.10.1 | 24 | 255.255.255.0 | 10.2.10.0 | 10.2.10.255 | 10.2.10.10 | - | OSPF passive | IGP; BGP qua aggregate 10.2.0.0/16 |
| R6 | mgmt0 | MGMT | 192.168.56.16 | 24 | 255.255.255.0 | 192.168.56.0 | 192.168.56.255 | 192.168.56.1 | - | none | không quảng bá, không redistribute |
| R6 | to-r5 | L06 | 10.2.56.2 | 30 | 255.255.255.252 | 10.2.56.0 | 10.2.56.3 | 10.2.56.1 | - | OSPF | IGP; BGP qua aggregate 10.2.0.0/16 |
| R6 | to-r7 | L07 | 10.255.67.1 | 30 | 255.255.255.252 | 10.255.67.0 | 10.255.67.3 | 10.255.67.2 | - | none | connected only; không IGP, không BGP |
| R6 | tv0 | L16 | 10.2.12.1 | 24 | 255.255.255.0 | 10.2.12.0 | 10.2.12.255 | 10.2.12.10 | - | OSPF passive | IGP; BGP qua aggregate 10.2.0.0/16 |
| R7 | mgmt0 | MGMT | 192.168.56.17 | 24 | 255.255.255.0 | 192.168.56.0 | 192.168.56.255 | 192.168.56.1 | - | none | không quảng bá, không redistribute |
| R7 | to-r6 | L07 | 10.255.67.2 | 30 | 255.255.255.252 | 10.255.67.0 | 10.255.67.3 | 10.255.67.1 | - | none | connected only; không IGP, không BGP |
| R7 | to-r8 | L08 | 10.3.78.1 | 30 | 255.255.255.252 | 10.3.78.0 | 10.3.78.3 | 10.3.78.2 | - | OSPF | IGP; BGP qua aggregate 10.3.0.0/16 |
| R7 | to-r9 | L09 | 10.3.79.1 | 30 | 255.255.255.252 | 10.3.79.0 | 10.3.79.3 | 10.3.79.2 | - | OSPF | IGP; BGP qua aggregate 10.3.0.0/16 |
| R7 | to-r2 | L04 | 10.255.27.2 | 30 | 255.255.255.252 | 10.255.27.0 | 10.255.27.3 | 10.255.27.1 | - | none | connected only; không IGP, không BGP |
| R8 | mgmt0 | MGMT | 192.168.56.18 | 24 | 255.255.255.0 | 192.168.56.0 | 192.168.56.255 | 192.168.56.1 | - | none | không quảng bá, không redistribute |
| R8 | to-r7 | L08 | 10.3.78.2 | 30 | 255.255.255.252 | 10.3.78.0 | 10.3.78.3 | 10.3.78.1 | - | OSPF | IGP; BGP qua aggregate 10.3.0.0/16 |
| R8 | lan0 | L12 | 10.3.1.1 | 24 | 255.255.255.0 | 10.3.1.0 | 10.3.1.255 | 10.3.1.10 | - | OSPF passive | IGP; BGP qua aggregate 10.3.0.0/16 |
| R9 | mgmt0 | MGMT | 192.168.56.19 | 24 | 255.255.255.0 | 192.168.56.0 | 192.168.56.255 | 192.168.56.1 | - | none | không quảng bá, không redistribute |
| R9 | to-r7 | L09 | 10.3.79.2 | 30 | 255.255.255.252 | 10.3.79.0 | 10.3.79.3 | 10.3.79.1 | - | OSPF | IGP; BGP qua aggregate 10.3.0.0/16 |
| R9 | lan0 | L13 | 10.3.2.1 | 24 | 255.255.255.0 | 10.3.2.0 | 10.3.2.255 | 10.3.2.10 | - | OSPF passive | IGP; BGP qua aggregate 10.3.0.0/16 |
| PC1 | mgmt0 | MGMT | 192.168.56.21 | 24 | 255.255.255.0 | 192.168.56.0 | 192.168.56.255 | 192.168.56.1 | - | none | không quảng bá, không redistribute |
| PC1 | data0 | L10 | 10.1.1.10 | 24 | 255.255.255.0 | 10.1.1.0 | 10.1.1.255 | 10.1.1.1 | 10.1.1.1 | none | IGP; BGP qua aggregate 10.1.0.0/16 |
| PC2 | mgmt0 | MGMT | 192.168.56.22 | 24 | 255.255.255.0 | 192.168.56.0 | 192.168.56.255 | 192.168.56.1 | - | none | không quảng bá, không redistribute |
| PC2 | data0 | L11 | 10.1.2.10 | 24 | 255.255.255.0 | 10.1.2.0 | 10.1.2.255 | 10.1.2.1 | 10.1.2.1 | none | IGP; BGP qua aggregate 10.1.0.0/16 |
| PC3 | mgmt0 | MGMT | 192.168.56.23 | 24 | 255.255.255.0 | 192.168.56.0 | 192.168.56.255 | 192.168.56.1 | - | none | không quảng bá, không redistribute |
| PC3 | data0 | L12 | 10.3.1.10 | 24 | 255.255.255.0 | 10.3.1.0 | 10.3.1.255 | 10.3.1.1 | 10.3.1.1 | none | IGP; BGP qua aggregate 10.3.0.0/16 |
| PC4 | mgmt0 | MGMT | 192.168.56.24 | 24 | 255.255.255.0 | 192.168.56.0 | 192.168.56.255 | 192.168.56.1 | - | none | không quảng bá, không redistribute |
| PC4 | data0 | L13 | 10.3.2.10 | 24 | 255.255.255.0 | 10.3.2.0 | 10.3.2.255 | 10.3.2.1 | 10.3.2.1 | none | IGP; BGP qua aggregate 10.3.0.0/16 |
| TV | mgmt0 | MGMT | 192.168.56.31 | 24 | 255.255.255.0 | 192.168.56.0 | 192.168.56.255 | 192.168.56.1 | - | none | không quảng bá, không redistribute |
| TV | data0 | L14 | 10.2.10.10 | 24 | 255.255.255.0 | 10.2.10.0 | 10.2.10.255 | 10.2.10.1 | 10.2.10.1 | none | IGP; BGP qua aggregate 10.2.0.0/16 |
| R1 | lo | LOOPBACK | 10.1.255.1 | 32 | 255.255.255.255 | 10.1.255.1 | - | - | - | RIPv2 advertised | IGP; BGP qua aggregate 10.1.0.0/16 |
| R2 | lo | LOOPBACK | 10.1.255.2 | 32 | 255.255.255.255 | 10.1.255.2 | - | - | - | RIPv2 advertised | IGP; BGP qua aggregate 10.1.0.0/16 |
| R3 | lo | LOOPBACK | 10.1.255.3 | 32 | 255.255.255.255 | 10.1.255.3 | - | - | - | RIPv2 advertised | IGP; BGP qua aggregate 10.1.0.0/16 |
| R4 | lo | LOOPBACK | 10.2.255.4 | 32 | 255.255.255.255 | 10.2.255.4 | - | - | - | OSPF advertised | IGP; BGP qua aggregate 10.2.0.0/16 |
| R5 | lo | LOOPBACK | 10.2.255.5 | 32 | 255.255.255.255 | 10.2.255.5 | - | - | - | OSPF advertised | IGP; BGP qua aggregate 10.2.0.0/16 |
| R6 | lo | LOOPBACK | 10.2.255.6 | 32 | 255.255.255.255 | 10.2.255.6 | - | - | - | OSPF advertised | IGP; BGP qua aggregate 10.2.0.0/16 |
| R7 | lo | LOOPBACK | 10.3.255.7 | 32 | 255.255.255.255 | 10.3.255.7 | - | - | - | OSPF advertised | IGP; BGP qua aggregate 10.3.0.0/16 |
| R8 | lo | LOOPBACK | 10.3.255.8 | 32 | 255.255.255.255 | 10.3.255.8 | - | - | - | OSPF advertised | IGP; BGP qua aggregate 10.3.0.0/16 |
| R9 | lo | LOOPBACK | 10.3.255.9 | 32 | 255.255.255.255 | 10.3.255.9 | - | - | - | OSPF advertised | IGP; BGP qua aggregate 10.3.0.0/16 |

Bảng trên là **baseline** (TV ở TV-R5). Các địa chỉ thay thế của TV có nguồn chuẩn là [tv_profiles.csv](../../topology/tv_profiles.csv); interface luôn là `data0`. Chi tiết: [13](../protocols/13_MULTICAST_DESIGN.md).

## Static route phục vụ RPF

R1, R3, R8, R9 có static `10.2.0.0/16` trỏ về router biên của ISP mình ([13](../protocols/13_MULTICAST_DESIGN.md)).

## Kiểm chứng

Kiểm tra số học: không trùng IP, không overlap giữa các segment, host không trùng network/broadcast, hai đầu link cùng subnet, gateway thuộc subnet (kết quả ở [DESIGN_REVIEW](../DESIGN_REVIEW.md)). `[PENDING VERIFICATION]` Trên laptop thứ hai phải xác nhận 192.168.56.0/24 không xung đột với mạng/VPN đang có và địa chỉ adapter host-only.

## Lỗi thường gặp

| Lỗi | Triệu chứng |
|---|---|
| Sai prefix length hai đầu link | Ping một chiều, OSPF không FULL |
| Loopback chưa vào IGP | iBGP Idle/Active, F3/F4 không chạy |
| Quên static Null0 | BGP không quảng bá aggregate |
