# 11 — Peering policy

Mục tiêu: chọn đường giữa hai ISP bằng policy, bật/tắt và failover được. Nền: [10](10_BGP_DESIGN.md).

## Level 1

Hai ISP nối dây trực tiếp để khỏi "quá cảnh" qua Tier 1. Mỗi ISP **tự quyết đường đi ra** của mình bằng cách chấm điểm (`LOCAL_PREF`) cho route nhận vào.

## Level 2 — công cụ

| Công cụ | Vai trò | Dùng? |
|---|---|---|
| LOCAL_PREF | Ưu tiên đường ra trong một AS; cao thắng; xét trước AS_PATH | **Chính** |
| AS_PATH (prepend) | Gợi ý cho AS khác về đường **vào** | Chỉ để giải thích |
| MED | Gợi ý đường vào giữa nhiều link tới **cùng** AS; mặc định không so MED giữa hai AS khác nhau | Không |
| Weight | Cục bộ một router, tùy implementation | Không |

Import route-map trên R2: `from-peer` (LP P), `from-transit` (LP T). R7 tương tự, **độc lập**. Export filter như [10](10_BGP_DESIGN.md): chỉ aggregate của mình.

## Scenario

Peering mặc định đã ngắn hơn (AS_PATH 65020 so với 65000 65020), nên SC-P2 là phép thử thật sự của LOCAL_PREF: nó ép đi đường **dài hơn**.

| Scenario | Peering | LP peer/transit ISP1 | ISP2 |
|---|---|---|---|
| SC-P0 | neighbor shutdown hai đầu | -/100 | -/100 |
| SC-P1 | up | 200/100 | 200/100 |
| SC-P2 | up | 50/100 | 50/100 |
| SC-PA | up | 200/100 | 50/100 |
| SC-P3 | L04 lỗi | 200/100 | 200/100 |
| SC-P4 | khôi phục | 200/100 | 200/100 |

| Scenario | Source → Destination | Expected AS_PATH (tại router biên nguồn) | Expected router path | Verification |
|---|---|---|---|---|
| P0, P2 | PC1→PC3 | 65000 65020 | R1 R2 R4 R5 R6 R7 R8 | `show bgp`, traceroute |
| P0, P2 | PC3→PC1 | 65000 65010 | R8 R7 R6 R5 R4 R2 R1 | như trên |
| P1, P4 | PC1→PC3 | 65020 | R1 R2 R7 R8 | như trên |
| P1, P4 | PC3→PC1 | 65010 | R8 R7 R2 R1 | như trên |
| PA | PC1→PC3 | 65020 | R1 R2 R7 R8 | traceroute |
| PA | PC3→PC1 | 65000 65010 | R8 R7 R6 R5 R4 R2 R1 | traceroute |
| P3 | PC1→PC3 | 65000 65020 | như P0 | ping liên tục, đếm gói mất |
| mọi | PC2↔PC4 | tương ứng | thay R1→R3, R8→R9 | như trên |

**SC-PA** minh họa: LOCAL_PREF chỉ lan trong một AS, không đi qua eBGP, nên ISP1 đổi LP không điều khiển chiều ISP2→ISP1. Muốn tác động chiều vào phải dùng AS_PATH prepend hoặc thỏa thuận với bên kia.

## Áp dụng và chuyển scenario

Đổi route-map rồi `clear bgp ... soft in`; bật/tắt bằng `neighbor X shutdown`. Lỗi SC-P3: ngắt cable ảo **cả hai đầu** (NIC 5 của R2 và R7). Không dựa vào việc đầu kia tự mất carrier trên Internal Network; chậm nhất hold timer (~9s) phát hiện `[PENDING đo]`. SC-P4: nối lại cả hai.

## Chống transit ngoài ý muốn

Kiểm tra `advertised-routes`: R2 gửi R7 đúng 10.1/16; gửi R4 đúng 10.1/16. Nếu thấy 10.2/16 hoặc prefix đối tác thì filter sai.

## Ảnh hưởng

| Thành phần | Ảnh hưởng |
|---|---|
| Multicast RPF | Không: 10.2/16 chỉ học từ Tier 1 (ISP không quảng bá lại cho nhau) |
| VPN | Underlay R1↔R8 đi theo policy; overlay không đổi |
| QoS | Đổi bottleneck: P1 dùng L04, P2 dùng L05 |
| Convergence | P3 mất gói trong thời gian hold timer |

**Cần hiểu để bảo vệ:** thứ tự best path (LOCAL_PREF → AS_PATH → origin → MED → eBGP hơn iBGP → ...), đường đi hai chiều độc lập, transit vs peering.
