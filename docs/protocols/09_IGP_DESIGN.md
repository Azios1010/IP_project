# 09 — IGP design

Mục tiêu: reachability trong từng AS và đường ra AS khác. Địa chỉ: [05](../architecture/05_IP_ADDRESSING_PLAN.md). Phần liên AS: [10](10_BGP_DESIGN.md).

## Level 1 — trực giác

IGP là bản đồ đường **trong một thành phố**. Router trong ISP không cần biết cả thế giới: chúng chỉ cần biết "muốn ra ngoài thì đi tới cổng thành (border router)". Cổng thành mới giữ bản đồ liên thành phố (BGP).

## Level 2 — kỹ thuật

| | ISP1 | Tier 1 | ISP2 |
|---|---|---|---|
| Protocol | RIPv2 (distance vector, hop count) | OSPFv2 (link state, SPF) | OSPFv2 |
| Router | R1, R2, R3 | R4, R5, R6 | R7, R8, R9 |
| Tham gia | L01, L02, loopback; lan0 passive | L05, L06, loopback; tv0 passive | L08, L09, loopback; lan0 passive |
| Area | — | 0 | 0 |
| Router ID | — | loopback | loopback |
| Network type / cost | metric +1 mỗi hop | point-to-point, cost 10 | point-to-point, cost 10 |
| Đường ra ngoài | R2 `default-information originate` | không default; iBGP ([10](10_BGP_DESIGN.md)) | R7 `default-information originate always` |

- **Vì sao default route ở ISP:** mỗi ISP chỉ có một điểm ra (R2, R7) nên default là đủ; redistribute BGP vào IGP không cần thiết và dễ gây loop. Phương án khác (redistribute BGP) bị loại.
- **`always` ở R7:** R7 không có default trong RIB (Tier 1 không quảng bá default), nên cần `always`. `[PENDING]` hành vi của ripd trên phiên bản FRR thực tế: nếu nó không quảng bá default khi RIB không có, thêm static default tới Null0 trên R2.
- **Một area:** 3 router, không cần multi-area.
- **Passive interface:** quảng bá subnet nhưng không gửi hello/update về phía PC, tránh host giả làm router.
- L03, L04, L07 **không** nằm trong IGP.

## Expected routing table (thiết kế)

| Router | IGP học được | Đường ra ngoài |
|---|---|---|
| R1 | 10.1.23.0/30, 10.1.2.0/24, 10.1.255.2-3 | 0.0.0.0/0 via 10.1.12.2 (RIP) |
| R3 | 10.1.12.0/30, 10.1.1.0/24, 10.1.255.1-2 | 0.0.0.0/0 via 10.1.23.1 |
| R2 | 10.1.1.0/24, 10.1.2.0/24, loopback R1, R3 | BGP; static 10.1.0.0/16 Null0 |
| R4 | 10.2.56.0/30, 10.2.10.0/24, loopback R5, R6 | BGP |
| R5 | loopback R4, R6, 10.2.11.0/24, 10.2.12.0/24 (LAN TV dự phòng luôn được quảng bá) | iBGP |
| R6 | 10.2.45.0/30, 10.2.10.0/24, loopback R4, R5 | BGP |
| R7 | LAN PC3, PC4, loopback R8, R9 | BGP; static 10.3.0.0/16 Null0 |
| R8 | 10.3.79.0/30, 10.3.2.0/24, loopback R7, R9 | 0.0.0.0/0 via 10.3.78.1 (OSPF E2) |
| R9 | tương tự R8 | 0.0.0.0/0 via 10.3.79.1 |

## Static route cho RPF

R1, R3, R8, R9 thêm static `10.2.0.0/16` qua router biên (R1→10.1.12.2, R3→10.1.23.1, R8→10.3.78.1, R9→10.3.79.1) `[DESIGN DECISION]`. Đường đi giống hệt default, nên không đổi forwarding; không redistribute. Không tạo loop: nếu R2/R7 mất route BGP 10.2/16 thì chúng không có default và drop gói. Lý do: [13](13_MULTICAST_DESIGN.md).

## Route selection

1. **Longest prefix match** trước: /24 nội bộ thắng /16 aggregate và default.
2. Cùng prefix: **administrative distance** (static 1, eBGP 20, OSPF 110, RIP 120, iBGP 200).
3. Cùng protocol: metric.
4. **Next-hop resolution:** next hop của iBGP là loopback, phải có route OSPF tới nó.

Convergence: OSPF hello 10s/dead 40s; RIP update 30s/timeout 180s. Không có đường dự phòng nội AS nên không chỉnh timer ở bản đầu.

## Kernel cần có (router) `[DESIGN DECISION]`

`ip_forward=1`; `rp_filter=0` (đường đi có thể bất đối xứng và gói ICMP có nguồn thuộc 10.255/16 không được quảng bá).

## Rủi ro redistribution

Không redistribute gì giữa IGP và BGP, không `redistribute connected` (sẽ lộ management). 

## Verification và debug

`show ip rip status`, `show ip ospf neighbor`, `show ip route`, `ip route get <dst>`.

| Triệu chứng | Nguyên nhân hay gặp |
|---|---|
| OSPF kẹt ExStart | MTU lệch |
| Không có neighbor | interface passive nhầm, subnet lệch, daemon chưa bật |
| R1 không có default | R2 thiếu `default-information originate` |
| Ping tới router xa mất chiều về | thiếu route về nguồn, kiểm tra `ip route get` ở đích |

**Cần hiểu để bảo vệ:** distance vector vs link state; split horizon và metric 16; vì sao không chạy IGP trên link inter-AS.
