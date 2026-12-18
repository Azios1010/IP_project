# 18 — Test plan

Mọi test: **NOT RUN**. Evidence lưu `results/<run-id>/<TC-id>/` (lệnh, thời điểm, output, PASS/FAIL/ERROR). Owner theo [19](19_TEAM_DEVELOPMENT_PLAN.md). Reset mặc định: về SC-P1, shaper OFF, TV ở L14, dừng traffic.

Không chỉ dùng ping: kết hợp routing table, BGP best path, traceroute, neighbor state, mroute, qdisc counters, đo tại receiver.

## Environment, topology, addressing, management

| ID | Req | Pri | Preconditions | Procedure / input | Expected | Evidence | Diagnosis | Reset | Owner | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| TC-ENV-01 | NFR-03 | P1 | — | đo RAM, disk, VBox version | trong guardrail | report | giải phóng tài nguyên | — | A | NOT RUN |
| TC-ENV-02 | REQ-03 | P0 | 1 VM thử | kiểm tra FRR daemons (gồm pimd), iperf, tc | đủ | versions | cài vào golden (cần phép) | tắt VM | A | NOT RUN |
| TC-ENV-03 | REQ-10, 13 | P0 | 1 VM | đọc kernel config: IP_MROUTE, PIMSM, SCH_HTB | bật | config lines | đổi kernel/base | tắt VM | B | NOT RUN |
| TC-ENV-04 | REQ-02 | P0 | 1 VM thử | gắn 5 NIC, boot | guest thấy 5 | `ip -br link` | phương án ở 06 | trả cấu hình VM thử | A | NOT RUN |
| TC-ENV-05 | NFR-04 | P0 | trước push | quét secret, image | 0 | scan | gỡ, đổi key | — | A+B | NOT RUN |
| TC-TOP-01 | REQ-01, 02 | P0 | CSV | validate | 3 AS, 9 R, 4 PC, 1 TV, 14 link mặc định | output | sửa CSV | — | A | NOT RUN |
| TC-TOP-02 | REQ-02 | P0 | đã provision | so NIC/intnet với interfaces.csv | khớp | showvminfo | nic-configurator | — | A | NOT RUN |
| TC-TOP-03 | REQ-11 | P1 | SC-MC-* | kiểm tra LAN của TV | đúng scenario | showvminfo | sửa NIC | L14 | B | NOT RUN |
| TC-IP-01 | REQ-06 | P0 | deploy | `ip addr` mọi VM so 05 | khớp | dump | netplan/MAC | — | A | NOT RUN |
| TC-IP-02 | REQ-06 | P0 | TC-IP-01 | ping peer mỗi link | thông | log | intnet, prefix | — | A | NOT RUN |
| TC-MGMT-01 | NFR-06 | P0 | boot | SSH 14 VM | thành công, key | log | lease, firewall | — | A | NOT RUN |
| TC-MGMT-02 | NFR-01 | P0 | routing up | tìm 192.168.56 trong RIB/BGP của router | chỉ connected mgmt0 | route dump | bỏ redistribute | — | A | NOT RUN |
| TC-MGMT-03 | REQ-07 | P0 | routing up | từ PC ping IP mgmt của PC khác; tắt data link rồi ping data IP | đều thất bại | log | firewall mgmt0 | bật link | A | NOT RUN |

## Routing, connectivity, peering

| ID | Req | Pri | Preconditions | Procedure / input | Expected | Evidence | Diagnosis | Reset | Owner | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| TC-RIP-01 | REQ-03 | P0 | ISP1 up | RIB R1, R2, R3 | route + default theo 09 | show ip route | ripd, network stmt | — | A | NOT RUN |
| TC-OSPF-01 | REQ-03 | P0 | T1, ISP2 up | neighbor, RIB | FULL; route theo 09 | show ip ospf neighbor | MTU, passive | — | A | NOT RUN |
| TC-BGP-01 | REQ-04 | P0 | IGP OK | summary | 6 session (5 ở P0) | summary | ASN, IP, loopback | — | A | NOT RUN |
| TC-BGP-02 | REQ-04 | P0 | BGP-01 | RIB R5 | có 10.1/16, 10.3/16 | show ip route bgp | iBGP, next-hop-self | — | A | NOT RUN |
| TC-BGP-03 | REQ-04 | P1 | BGP-01 | advertised-routes mỗi eBGP | đúng bảng export ở 10 | output | prefix-list | — | A | NOT RUN |
| TC-E2E-01 | REQ-07 | P0 | SC-P0 | ping + traceroute ma trận dưới | 12/12 | log | `ip route get` từng hop | — | A | NOT RUN |
| TC-PEER-01 | REQ-08 | P0 | SC-P0 rồi P1 | bật/tắt peering | session theo scenario | summary | L04 | P1 | A | NOT RUN |
| TC-POL-01 | REQ-09 | P0 | SC-P1 | best path 10.3/16 tại R2, traceroute | path 65020, qua L04 | show bgp | route-map in | — | A | NOT RUN |
| TC-POL-02 | REQ-09 | P0 | SC-P2 | như trên | 65000 65020, qua Tier 1 | show bgp | LP, clear soft | P1 | A | NOT RUN |
| TC-POL-03 | REQ-09 | P1 | SC-PA | traceroute hai chiều | bất đối xứng theo 11 | 2 traceroute | LP R7 | P1 | A | NOT RUN |
| TC-POL-04 | REQ-09 | P1 | SC-P0 | E2E lại | đường Tier 1 | log | shutdown hai đầu | P1 | A | NOT RUN |
| TC-FO-01 | REQ-09 | P0 | SC-P1, ping 0.2s | ngắt L04 (SC-P3), rồi khôi phục (P4) | fallback ≤ ~10s; quay lại L04 | ping seq, BGP log | timers | P1 | A | NOT RUN |

Ma trận TC-E2E-01 (mỗi ô là một chiều, tất cả NOT RUN):

| từ \ đến | PC1 | PC2 | PC3 | PC4 |
|---|---|---|---|---|
| PC1 | — | 1 | 2 | 3 |
| PC2 | 4 | — | 5 | 6 |
| PC3 | 7 | 8 | — | 9 |
| PC4 | 10 | 11 | 12 | — |

## VPN, multicast, QoS

| ID | Req | Pri | Preconditions | Procedure / input | Expected | Evidence | Diagnosis | Reset | Owner | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| TC-VPN-01 | REQ-14 | P1 | SC-VPN | tunnel state, ping PC1↔PC3 | thông qua gre-vpn | ip -d, route | static, MTU | gỡ VPN | B | NOT RUN |
| TC-VPN-02 | REQ-14 | P1 | VPN-01 | capture 20 gói L03/L04 | ESP, không thấy ICMP rõ | tóm tắt capture | SA/SPI | gỡ VPN | B | NOT RUN |
| TC-VPN-03 | REQ-14 | P1 | sau VPN | tắt VPN, E2E | thông như trước | log | route còn sót | — | B | NOT RUN |
| TC-MC-01 | REQ-10 | P0 | E2E OK | M1 ở 13 | PC3 nhận | mroute, seq | 13 debug | stop | B | NOT RUN |
| TC-MC-02 | REQ-10 | P0 | MC-01 | M2 | PC3, PC4 nhận | mroute R7 | IGMP R9 | stop | B | NOT RUN |
| TC-MC-03 | REQ-10 | P0 | MC-02 | M3 | 4 receiver | 4 log | RPF R2 | stop | B | NOT RUN |
| TC-MC-04 | REQ-10 | P1 | MC-03 | M4 leave | prune | mroute R9 | IGMP timer | join lại | B | NOT RUN |
| TC-MC-05 | REQ-11 | P0 | MC-03 | M5 đổi IP; dời R4, R6 | nhận từ S mới, receiver không đổi | log S, mroute | FHR, tv0 | L14 | B | NOT RUN |
| TC-MC-06 | REQ-10 | P2 | không receiver | M6 | không forward xuống | counters | join sót | stop | B | NOT RUN |
| TC-MC-07 | REQ-10 | P1 | MC-03 | M7 đổi P0/P1/P2 | cây giữ nguyên | mroute trước/sau | RPF | P1 | B | NOT RUN |
| TC-QOS-01 | REQ-12 | P0 | E2E OK | E0, E1 ở 14 | đường ≥ 3×C | report | CPU, offload | xóa qdisc | B | NOT RUN |
| TC-QOS-02 | REQ-12 | P0 | QOS-01 | E2 | 4 flow, không mất | report | đường đi, bind | stop | B | NOT RUN |
| TC-QOS-03 | REQ-13 | P0 | SC-Q1-OFF | E3 ×5 | F1, F2 ≤ 70% offered | report | offered thấp | xóa qdisc | B | NOT RUN |
| TC-QOS-04 | REQ-13 | P0 | SC-Q1-ON | E4 ×5 | F1, F2 ≥ 95%, loss ≤ 2% | report, tc -s | filter | xóa qdisc | B | NOT RUN |
| TC-QOS-05 | REQ-13 | P1 | SC-Q2-OFF/ON | E5 | tương tự; F4 không đổi | report | path | P1 | B | NOT RUN |
| TC-QOS-06 | REQ-13 | P2 | SC-Q1-ON | E6 | F1/F2 ổn định, có borrowing | time series | ceil | xóa qdisc | B | NOT RUN |
| TC-QOS-07 | REQ-07 | P1 | shaper ON, quá tải | neighbor + ping | adjacency giữ nguyên | log | control class | xóa qdisc | B | NOT RUN |

## Reproducibility, offline, resource

| ID | Req | Pri | Preconditions | Procedure / input | Expected | Evidence | Diagnosis | Reset | Owner | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| TC-REP-01 | NFR-02 | P1 | máy 2 | quy trình 16 | core test PASS | manifest | local config | stop | B | NOT RUN |
| TC-REP-02 | NFR-06 | P1 | đã provision | chạy provision/deploy lần 2 | không thay đổi | dry-run diff | so sánh state | — | A | NOT RUN |
| TC-OFF-01 | NFR-01 | P0 | ngắt mạng host | chạy demo 17 | đủ bước | log | phụ thuộc còn sót | bật mạng sau khi stop | A | NOT RUN |
| TC-RES-01 | NFR-03 | P0 | 1 rồi 14 VM | đo RAM idle, overhead | còn ≥ 1.5 GiB | số đo | profile | stop | B | NOT RUN |
| TC-RES-02 | NFR-03 | P1 | sau nhiều lần lab | đo disk tăng | ≥ 8 GiB trống | kích thước VDI | log, apt | — | B | NOT RUN |
