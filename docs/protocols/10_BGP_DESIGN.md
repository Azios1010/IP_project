# 10 — BGP design

Mục tiêu: reachability liên AS, không blackhole, không transit ngoài ý muốn. Policy peering: [11](11_PEERING_POLICY.md).

## Level 1

BGP là thỏa thuận giữa các nhà mạng: "tôi nhận gói cho dải địa chỉ này". Mỗi AS chỉ giới thiệu dải của mình; Tier 1 chuyển lời giữa hai ISP. `AS_PATH` là danh sách các AS đã đi qua.

## Adjacency

| Session | Loại | Địa chỉ | Ghi chú |
|---|---|---|---|
| R2–R4 | eBGP 65010/65000 | 10.255.24.1 ↔ .2 | L03 |
| R2–R7 | eBGP 65010/65020 | 10.255.27.1 ↔ .2 | L04, optional |
| R6–R7 | eBGP 65000/65020 | 10.255.67.1 ↔ .2 | L07 |
| R4–R5, R4–R6, R5–R6 | iBGP 65000 | loopback, `update-source lo` | full mesh |

6 session: 3 eBGP + 3 iBGP (5 khi SC-P0). BGP router-id = loopback. eBGP nối trực tiếp nên không cần multihop. Timer 3/9 để failover nhanh trong demo.

## R5 và blackhole

R4 nhận route ISP1 qua eBGP; R6 nhận route ISP2. Gói từ ISP1 sang ISP2 đi R4 → **R5** → R6, nên R5 phải biết 10.3.0.0/16.

| | A: iBGP full mesh R4–R5–R6 | B: iBGP chỉ R4–R6 |
|---|---|---|
| R5 biết route ngoài | Có | Không: drop (blackhole) trừ khi redistribute BGP vào OSPF hoặc tunnel/MPLS |
| Độ phức tạp | 3 session | 1 session + cơ chế bù |

**Chọn A.** iBGP không quảng bá lại route học từ iBGP, nên mọi cặp phải có session. R4 và R6 đặt `next-hop-self` để next hop là loopback của chúng (đã có trong OSPF), không phải địa chỉ 10.255/16 mà R5 không biết.

## Origination

| Router | Quảng bá | Cơ chế |
|---|---|---|
| R2 | 10.1.0.0/16 | static Null0 + `network` |
| R7 | 10.3.0.0/16 | như trên |
| R4, R6 | 10.2.0.0/16 | như trên |

Một aggregate mỗi AS: bảng BGP chỉ 3 prefix, dễ giải thích; TV dời trong 10.2/16 không đổi BGP; loopback cho F3/F4 và RP được bao phủ. Trade-off: không điều khiển được policy theo từng LAN.

## Aggregate khi mất một LAN (TC-BGP-04)

Ví dụ tắt `lan0` trên R1 (mất 10.1.1.0/24):

| Giai đoạn | R2 | AS khác | PC1 | PC2 |
|---|---|---|---|---|
| Bình thường | /24 qua RIP + static 10.1/16 Null0 | thấy 10.1.0.0/16 | tới được | tới được |
| LAN1 lỗi | mất /24; gói đến 10.1.1.10 khớp /16 → Null0 | **vẫn** thấy 10.1.0.0/16 | không tới được | tới được |
| Khôi phục | /24 trở lại, longest prefix match thắng /16 | không đổi | tới được | tới được |

Route aggregate phản ánh **reachability của control plane**, không bảo đảm host còn sống. Null0 giữ aggregate ổn định và drop sạch phần không tồn tại. Chấp nhận trade-off này thay vì quảng bá từng /24. Thời gian RIP rút route `[PENDING RUNTIME VERIFICATION]`.

## Import/export policy

| Neighbor | Export cho phép | Import cho phép |
|---|---|---|
| R2 → Tier 1, R2 → R7 | chỉ 10.1.0.0/16 | R4: 10.2/16, 10.3/16. R7: 10.3/16 |
| R7 → Tier 1, R7 → R2 | chỉ 10.3.0.0/16 | R6: 10.1/16, 10.2/16. R2: 10.1/16 |
| R4 → R2 | 10.2/16, 10.3/16 | 10.1/16 |
| R6 → R7 | 10.2/16, 10.1/16 | 10.3/16 |

Mọi eBGP neighbor có prefix-list + route-map tường minh cả hai chiều (phiên bản FRR cũ không bắt buộc policy, nên không được dựa vào mặc định). ISP chỉ export prefix của mình nên **không thành transit**. Loop prevention: eBGP loại route có ASN của mình trong AS_PATH.

## Packet walkthrough PC1 (10.1.1.10) → PC3 (10.3.1.10), SC-P0

| Hop | Tra cứu | Next hop |
|---|---|---|
| PC1 | default | R1 10.1.1.1 |
| R1 | RIP default | R2 10.1.12.2 |
| R2 | BGP 10.3/16, path 65000 65020 | 10.255.24.2 (R4) |
| R4 | iBGP 10.3/16, NH 10.2.255.6; resolve qua OSPF | R5 |
| R5 | iBGP 10.3/16, NH 10.2.255.6 | R6 |
| R6 | eBGP 10.3/16 | R7 10.255.67.2 |
| R7 | OSPF 10.3.1.0/24 | R8 |
| R8 | connected | PC3 |

**Chiều về PC3→PC1:** R8 default → R7 (BGP 10.1/16) → R6 → R5 → R4 → R2 (RIP 10.1.1.0/24) → R1 → PC1. **PC2↔PC4** giống hệt, khác ở R3 (đầu ISP1) và R9 (đầu ISP2).

## Router-generated traffic và RPF

- F3 dùng loopback 10.1.255.2 → 10.3.255.7 (nằm trong aggregate, theo policy). F4: 10.2.255.4 → 10.2.255.6 đi OSPF.
- Router phải gửi với source là loopback (`-B`); nếu để kernel chọn địa chỉ link 10.255/16 thì không có đường về.
- RPF multicast: R2 và R7 tra 10.2/16 từ eBGP; R1, R3, R8, R9 tra qua default ([13](13_MULTICAST_DESIGN.md)).

## Verification và debug

`show bgp ipv4 unicast summary`, `show bgp ipv4 unicast 10.3.0.0/16`, `show ip route bgp`, `neighbors X advertised-routes`.

| Triệu chứng | Kiểm tra |
|---|---|
| Idle/Active | IP neighbor, ASN, link, loopback trong OSPF (iBGP) |
| Route có nhưng inaccessible | thiếu `next-hop-self` |
| Aggregate không được quảng bá | thiếu static Null0 |
| Traceroute có dấu `*` ở link inter-AS | bình thường nếu nguồn ICMP thuộc 10.255/16; xác nhận bằng routing table |

**Cần hiểu để bảo vệ:** eBGP vs iBGP, iBGP split horizon, next-hop-self, vì sao R5 cần BGP.
