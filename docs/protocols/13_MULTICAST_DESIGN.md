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
| Group | 239.1.1.1 (TV), 239.1.1.2 (test), UDP port 5500 |
| RP | 10.2.255.5 (R5), cấu hình trên cả 9 router cho 239.0.0.0/8 |
| Source | 10.2.10.10; đổi IP: 10.2.10.20; dời: 10.2.11.10 (R4), 10.2.12.10 (R6) |
| IGMP | trên lan0 của R1, R3, R8, R9; v3 mặc định với any-source join (v2 cũng chấp nhận được) |
| PIM interface | mọi link router–router L01–L09, lan0, tv0 |
| Last-hop router | R1, R3, R8, R9 |
| First-hop router | R5 (mặc định), R4 hoặc R6 khi dời |
| TTL | 16 (mặc định multicast là 1: lỗi kinh điển) |

Đặt RP ở R5 vì nằm giữa Tier 1 và được bao bởi 10.2/16. Khi TV ở R5, FHR trùng RP nên **không thấy PIM Register**; dời TV sang R4/R6 để trình diễn Register.

Dời TV sang R4/R6 đòi hỏi đổi NIC **và** IP/gateway của chính TV (scenario controller áp một profile cho mỗi vị trí). Receiver và router không đổi cấu hình vì `tv0` trên R4, R6 đã bật OSPF passive và PIM sẵn.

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
  LH->>S: PIM Join (S,G) - chuyển SPT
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

| Router | RPF về RP/nguồn (10.2/16) qua |
|---|---|
| R2 | eBGP từ R4 |
| R7 | eBGP từ R6 |
| R1, R3, R8, R9 | **default route** |
| R4, R6 | OSPF |

Vì ISP không quảng bá prefix Tier 1 cho nhau, 10.2/16 không bao giờ đi L04: **policy peering không thể làm hỏng RPF của nguồn Tier 1**.

`[PENDING VERIFICATION]` pimd phải resolve được RP/nguồn **qua default route** trên R1, R3, R8, R9; có thể cần `ip nht resolve-via-default` tùy profile FRR. Nếu không được: thêm static 10.2.0.0/16 trên bốn router này.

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
| M5 (TC-MC-05) | M3 | đổi IP, rồi dời TV | (S,G) mới | theo FHR mới | S trong log đổi | FHR thiếu PIM/tv0 |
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
