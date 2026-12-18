# 13 — Multicast design (Internet TV)

## Level 1

Unicast: đài gửi 4 bản cho 4 người. Multicast: đài gửi **một** bản, router nhân bản ở ngã rẽ. Người xem chỉ nói "tôi muốn kênh 239.1.1.1", không cần biết đài ở đâu. **Rendezvous Point** là quầy thông tin nơi đài và người xem gặp nhau.

## Lựa chọn

| Phương án | Đánh giá |
|---|---|
| Unicast replication | Không phải multicast; tải tăng theo số người xem |
| Broadcast | Không qua router |
| Static multicast route (smcroute) | Phải biết trước nguồn và đường; hỏng khi nguồn đổi |
| SSM (232/8, IGMPv3) | Receiver phải biết địa chỉ nguồn: trái REQ-11 |
| PIM Dense Mode | Flood-and-prune; đơn giản nhưng lãng phí, FRR hỗ trợ hạn chế |
| **PIM Sparse Mode + ASM + static RP** | **Chọn** `[DESIGN DECISION]` |

Trade-off: RP là điểm tập trung, static RP không tự dự phòng. BSR/Anycast RP không cần cho lab.

## Tham số

| Mục | Giá trị |
|---|---|
| Group | 239.1.1.1 (TV), 239.1.1.2 (test), UDP port 5500 (nguồn chuẩn: [services.csv](../../topology/services.csv)) |
| RP | 10.2.255.5 (R5), cấu hình trên cả 9 router cho 239.0.0.0/8 |
| Source | profile TV-R5, TV-R5-ALT, TV-R4, TV-R6 trong [tv_profiles.csv](../../topology/tv_profiles.csv) |
| IGMP | trên lan0 của R1, R3, R8, R9; v3 mặc định với any-source join (v2 cũng chấp nhận được) |
| PIM interface | mọi link router–router L01–L09, lan0, tv0 |
| Last-hop router | R1, R3, R8, R9 |
| First-hop router | R5 (mặc định), R4 hoặc R6 khi dời |
| TTL | 16 (mặc định multicast là 1: lỗi kinh điển) |

Đặt RP ở R5 vì nằm giữa Tier 1 và được bao bởi 10.2/16. Khi TV ở R5, FHR trùng RP nên **không thấy PIM Register**; dời TV sang R4/R6 để trình diễn Register.

## Source mobility

Hai bài test khác nhau:

| | A. Đổi IP, cùng LAN (TV-R5 → TV-R5-ALT) | B. Dời router (TV-R5 → TV-R4/TV-R6) |
|---|---|---|
| Trạng thái VM | đang chạy | **tắt TV** (là một phần của scenario) |
| Thao tác | đổi địa chỉ `data0`, khởi động lại sender bind địa chỉ mới | shutdown → đổi Internal Network của NIC slot 2 → boot → áp IP/gateway của profile → start sender |
| Router, receiver | không đổi | không đổi (`tv0` đã sẵn OSPF passive và PIM) |
| Reset | về TV-R5 | quy trình ngược về TV-R5 |

Không có zero-downtime. Đo riêng: T_down (dừng sender cũ → ...), T_reconfig (đổi NIC), T_boot (boot đến SSH sẵn sàng), T_mcast (start sender → (S,G) tại last-hop), T_recover (start sender → gói đầu tại receiver). Tổng gián đoạn = từ gói cuối của nguồn cũ đến gói đầu của nguồn mới. Đổi NIC khi VM đang chạy (`controlvm`) là tùy chọn, chưa kiểm chứng.

## Level 2 — trạng thái

- **Unicast RIB** dùng cho **RPF**: gói từ S chỉ được nhận trên interface mà router sẽ dùng để gửi về S. **Multicast state** (mroute/MFC) là bảng riêng gồm IIF và OIL.
- **(\*,G):** cây chung gốc RP. **(S,G):** cây riêng gốc nguồn. Last-hop router chuyển sang **SPT** khi nhận gói đầu (mặc định FRR).

```mermaid
sequenceDiagram
  participant PC as PC3
  participant LH as R8
  participant RP as R5
  participant S as TV
  PC->>LH: IGMP join 239.1.1.1
  LH->>RP: PIM Join (*,G) theo RPF về RP (qua R7, R6)
  S->>RP: data (FHR đăng ký bằng PIM Register nếu FHR khác RP)
  RP->>LH: data theo shared tree
  LH->>RP: PIM Join (S,G) hop-by-hop về phía nguồn - chuyển SPT
  LH->>RP: Prune (S,G,rpt) nếu RPF khác
```

| Tình huống | Hành vi mong đợi |
|---|---|
| Join trước khi có nguồn | Có (\*,G) tới RP, chưa có traffic |
| Nguồn xuất hiện sau | Register/forward; (S,G) được tạo; receiver nhận mà không đổi gì |
| Receiver leave | IGMP leave → query → prune; nhánh khác không ảnh hưởng |
| Nguồn đổi IP | (S,G) mới; (S,G) cũ tự hết hạn (~210s) |
| Nguồn đổi vị trí | FHR mới Register; SPT dựng lại theo RPF mới |
| Hai nguồn cùng lúc (2 IP trên TV) | hai (S,G), receiver nhận cả hai: đặc tính của ASM |
| Peering đổi | Không đổi cây (xem dưới) |

## RPF và routing

**Quyết định:** không dựa vào default route cho RPF.

| Phương án | Đánh giá |
|---|---|
| A. RPF qua default | Phụ thuộc hành vi nexthop tracking/pimd của từng phiên bản FRR; chỉ dùng nếu đã kiểm chứng |
| **B. Static `10.2.0.0/16` trên R1, R3, R8, R9** `[DESIGN DECISION]` | Cùng next hop với default, không loop, không đụng connected/IGP/BGP; bớt một ẩn số |

Có route unicast **chưa** bảo đảm PIM chạy: còn cần PIM neighbor trên interface RPF, kernel MFC và RP đúng. Mọi điều này `[PENDING RUNTIME VERIFICATION]` (TC-MC-08).

### Ma trận RPF mong đợi (upstream interface)

| Router | RP 10.2.255.5 | Nguồn TV-R5 | Nguồn TV-R4 | Nguồn TV-R6 | Route source |
|---|---|---|---|---|---|
| R1 | to-r2 | to-r2 | to-r2 | to-r2 | static |
| R2 | to-r4 | to-r4 | to-r4 | to-r4 | eBGP 10.2/16 |
| R3 | to-r2 | to-r2 | to-r2 | to-r2 | static |
| R4 | to-r5 | to-r5 | tv0 | to-r5 | OSPF / connected |
| R5 | local (RP) | tv0 | to-r4 | to-r6 | OSPF / connected |
| R6 | to-r5 | to-r5 | to-r5 | tv0 | OSPF / connected |
| R7 | to-r6 | to-r6 | to-r6 | to-r6 | eBGP 10.2/16 |
| R8 | to-r7 | to-r7 | to-r7 | to-r7 | static |
| R9 | to-r7 | to-r7 | to-r7 | to-r7 | static |

TV-R5-ALT giống TV-R5. Ma trận **không đổi** ở baseline (SC-P0), ưu tiên peering (SC-P1), ưu tiên Tier 1 (SC-P2), bất đối xứng (SC-PA) và lỗi peering, vì 10.2/16 chỉ học từ Tier 1. Cột RP quyết định **shared tree (\*,G)**; cột nguồn quyết định **SPT (S,G)** và thay đổi khi nguồn dời.

## Một PIM domain, không MBGP/MSDP

Cả 3 AS dùng chung một RP. Unicast và multicast cùng topology nên RPF dùng route BGP/IGP thường, không cần MBGP; chỉ một RP nên không cần MSDP. **Giới hạn so với Internet thật:** mỗi AS thường có RP riêng, cần MSDP/MBGP và policy; liên miền chủ yếu dùng SSM. Phải nói rõ điều này khi bảo vệ.

## Ứng dụng phát/nhận

Ưu tiên iperf2 (`-u`, group, `-T 16`, `-B` data address) nếu có. **iperf3 không hỗ trợ multicast.** Dự phòng: sender/receiver UDP bằng Python (in IP nguồn và sequence number, hữu ích để chứng minh nguồn đổi) `[PENDING Python trên guest]`. Luôn chỉ định interface để không đi ra mgmt0.

## Test tối thiểu

| ID | Precondition | Action | Expected state | Path | Evidence | Nếu fail |
|---|---|---|---|---|---|---|
| M1 (TC-MC-01) | unicast OK | PC3 join, TV phát | (\*,G), (S,G) | TV R5 R6 R7 R8 PC3 | mroute, sequence | RP/RPF/TTL |
| M2 (TC-MC-02) | M1 | thêm PC4 | OIL R7 có 2 nhánh | nhân bản ở R7 | counters L07 không tăng gấp đôi | IGMP R9 |
| M3 (TC-MC-03) | M2 | PC1, PC2 join | 4 receiver | nhân bản ở R5, R2, R7 | 4 log | R2 RPF |
| M4 (TC-MC-04) | M3 | PC4 leave | prune tới R9 | còn 3 | mroute R9 rỗng | IGMP timer |
| M5 (TC-MC-05) | M3 | đổi IP (A), rồi dời TV (B) | (S,G) mới | theo FHR mới | S trong log đổi | FHR thiếu PIM/tv0 |
| M6 (TC-MC-06) | không receiver | TV phát | không forward xuống | chỉ tới FHR/RP | counters = 0 | join còn sót |
| M7 (TC-MC-07) | M3 | đổi P0↔P1↔P2 | cây không đổi | không qua L04 | mroute trước/sau | RPF bị đổi |

## Debug

`show ip pim neighbor`, `show ip pim rp-info`, `show ip igmp groups`, `show ip mroute`, `show ip pim upstream`, `show ip rpf <src>`, `ip mroute`.

| Triệu chứng | Nghi ngờ |
|---|---|
| Không có (\*,G) | IGMP/`ip pim` thiếu trên lan0 |
| (S,G) có, không forward | RPF fail: IIF không khớp |
| Chỉ tới được vài hop | TTL thấp |
| Không có neighbor | PIM thiếu một đầu, firewall |

**Cần hiểu:** RPF, shared tree vs SPT, Register, vì sao ASM phù hợp nguồn chưa biết.
