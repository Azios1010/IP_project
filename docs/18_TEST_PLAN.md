# 18 — Test plan

Mọi test hiện ở trạng thái **NOT_RUN**. Kết quả hợp lệ: `PASS`, `FAIL`, `ERROR`, `SKIPPED`, `BLOCKED`, `NOT_RUN`, `INCONCLUSIVE` (schema ở [SHARED_CONTRACT](SHARED_CONTRACT.md)). Kết quả bằng mock **không** tính là test mạng.

## Vòng đời và fixture

- **Test** không tự phá fixture. Nó chỉ hoàn tác thay đổi riêng của mình (cột Restore).
- **Suite** setup fixture một lần, chạy các test theo thứ tự, teardown một lần.
- **Chạy độc lập:** runner tự setup fixture của test (và fixture cha), chạy, teardown. Mọi test dưới đây chạy độc lập được theo cách này; "Cần trước" là điều kiện phải PASS, nếu không thì `BLOCKED`.
- **Precondition** = fixture đã verify + "Cần trước". **Postcondition** = đúng trạng thái fixture sau Restore.
- Trước mỗi suite, runner **kiểm tra** trạng thái thật (scenario, qdisc, TV profile, tiến trình traffic) thay vì tin vào lần chạy trước. Teardown chạy cả khi test FAIL; teardown lỗi thì đánh `ERROR` và dừng suite.

| Fixture | Dựa trên | Setup | Teardown |
|---|---|---|---|
| FX-STATIC | — | đọc repo | không |
| FX-VM1 | — | một VM thử (**cần người dùng cho phép**) | tắt, gỡ VM thử của project |
| FX-LAB | — | provision, bootstrap, deploy, SC-P1 | giữ VM |
| FX-BASE | FX-LAB | SC-P1, không qdisc, TV-R5, không traffic, VPN off | xác minh lại trạng thái này |
| FX-VPN | FX-BASE | SC-VPN-PEER (tunnel, SA, static) | gỡ VPN |
| FX-MC | FX-BASE | sender TV chạy, receiver PC3 join | dừng traffic, TV-R5 |
| FX-QOS-Q1 | FX-BASE | SC-P2, iperf server sẵn sàng | gỡ qdisc, dừng iperf, SC-P1 |

Trong FX-QOS-Q1, shaper đổi giữa BASE và HTB theo từng test nhưng capacity giữ nguyên; giữa các run dừng client, đọc rồi reset counter.

## Environment, bootstrap, topology (suite TS-ENV, TS-BOOT, TS-TOP)

| ID | Req | Pri | Fixture | Cần trước | Action (kèm setup riêng) | Expected | Evidence | Restore | Diagnosis | Owner |
|---|---|---|---|---|---|---|---|---|---|---|
| TC-ENV-01 | NFR-03 | P1 | FX-STATIC | - | đo RAM, disk, phiên bản VirtualBox | trong guardrail | report | - | giải phóng tài nguyên | A |
| TC-ENV-02 | REQ-03 | P0 | FX-VM1 | - | liệt kê FRR daemon (gồm pimd), iperf, tc, python3 | đủ | versions | - | cần cài vào golden (xin phép) | A |
| TC-ENV-03 | REQ-10 | P0 | FX-VM1 | - | đọc kernel config IP_MROUTE, PIMSM, SCH_HTB | bật | config lines | - | đổi base | B |
| TC-ENV-04 | REQ-02 | P0 | FX-VM1 | - | gắn 5 NIC bằng VBoxManage, boot | guest thấy 5 | `ip -br link` | cấu hình NIC cũ | phương án ở 06 | A |
| TC-ENV-05 | NFR-04 | P0 | FX-STATIC | - | quét secret và artifact trước push | 0 finding | scan | - | gỡ, đổi key | A+B |
| TC-BOOT-01 | NFR-06 | P0 | FX-VM1 | TC-ENV-02 | boot clone thử, chỉ NIC 1 cắm cable | có lease tra được theo MAC | findlease | - | DHCP server, name glob | A |
| TC-BOOT-02 | NFR-06 | P0 | FX-VM1 | TC-BOOT-01 | SSH bằng key, so MAC, ghi known_hosts | đúng guest, không hỏi password | log | xóa entry test | key, cá nhân hóa | A |
| TC-BOOT-03 | NFR-06 | P0 | FX-VM1 | TC-BOOT-02 | stage 5-6 sang IP tĩnh | SSH IP tĩnh; không default route; tên đúng | `ip addr`, `ip route` | về bootstrap | netplan, MAC | A |
| TC-BOOT-04 | NFR-02 | P0 | FX-VM1 | TC-BOOT-03 | tạo clone thứ hai, so identity; thử recovery console | machine-id và host key khác; recovery được | hash, fingerprint | gỡ clone thứ hai | niêm phong golden | A |
| TC-TOP-01 | REQ-01 | P0 | FX-STATIC | - | validate CSV | 3 AS, 9 router, 4 PC, 1 TV, 14 link mặc định | output | - | sửa CSV | A |
| TC-TOP-02 | REQ-02 | P0 | FX-LAB | TC-BOOT-03 | so NIC/intnet với interfaces.csv | khớp | showvminfo | - | nic-configurator | A |
| TC-TOP-03 | REQ-11 | P1 | FX-LAB | TC-TOP-02 | so NIC của TV với profile đang chọn | đúng intnet | showvminfo | TV-R5 | đổi NIC | B |

## Addressing và management (TS-NET)

| ID | Req | Pri | Fixture | Cần trước | Action (kèm setup riêng) | Expected | Evidence | Restore | Diagnosis | Owner |
|---|---|---|---|---|---|---|---|---|---|---|
| TC-IP-01 | REQ-06 | P0 | FX-BASE | - | `ip addr` mọi VM so 05 | khớp | dump | - | netplan, MAC | A |
| TC-IP-02 | REQ-06 | P0 | FX-BASE | TC-IP-01 | ping peer mỗi link | thông | log | - | intnet, prefix | A |
| TC-MGMT-01 | NFR-06 | P0 | FX-LAB | - | SSH 14 VM | thành công bằng key | log | - | lease, firewall | A |
| TC-MGMT-02 | NFR-01 | P0 | FX-BASE | - | tìm 192.168.56 trong RIB/BGP | chỉ connected mgmt0 | route dump | - | bỏ redistribute | A |
| TC-MGMT-03 | REQ-07 | P0 | FX-BASE | TC-E2E-01 | PC ping mgmt của PC khác; tắt data0 PC3 rồi ping data IP | đều thất bại | log | bật data0 | firewall | A |

## Routing và peering (TS-ROUTE, TS-PEER)

| ID | Req | Pri | Fixture | Cần trước | Action (kèm setup riêng) | Expected | Evidence | Restore | Diagnosis | Owner |
|---|---|---|---|---|---|---|---|---|---|---|
| TC-RIP-01 | REQ-03 | P0 | FX-BASE | TC-IP-02 | RIB R1-R3 | theo 09 | show ip route | - | ripd | A |
| TC-OSPF-01 | REQ-03 | P0 | FX-BASE | TC-IP-02 | neighbor, RIB Tier 1 và ISP2 | FULL, theo 09 | show ip ospf neighbor | - | MTU, passive | A |
| TC-BGP-01 | REQ-04 | P0 | FX-BASE | TC-OSPF-01 | summary | 6 session (5 ở P0) | summary | - | ASN, loopback | A |
| TC-BGP-02 | REQ-04 | P0 | FX-BASE | TC-BGP-01 | RIB R5 | có 10.1/16, 10.3/16 | show ip route bgp | - | next-hop-self | A |
| TC-BGP-03 | REQ-04 | P1 | FX-BASE | TC-BGP-01 | advertised-routes mỗi eBGP | đúng bảng export ở 10 | output | - | prefix-list | A |
| TC-BGP-04 | REQ-04 | P2 | FX-BASE | TC-E2E-01 | tắt lan0 R1, kiểm tra, bật lại | aggregate còn; PC1 mất, PC2 thông; phục hồi | route, ping, BGP | bật lan0 và chờ /24 | Null0, RIP | A |
| TC-E2E-01 | REQ-07 | P0 | FX-BASE | TC-BGP-01 | đặt SC-P0, ma trận dưới + traceroute | 12/12 | log | SC-P1 | `ip route get` từng hop | A |
| TC-PEER-01 | REQ-08 | P0 | FX-BASE | TC-BGP-01 | SC-P0 rồi SC-P1 | session theo scenario | summary | SC-P1 | L04 | A |
| TC-POL-01 | REQ-09 | P0 | FX-BASE | TC-PEER-01 | best path 10.3/16 tại R2 | 65020, qua L04 | show bgp, traceroute | - | route-map | A |
| TC-POL-02 | REQ-09 | P0 | FX-BASE | TC-PEER-01 | đặt SC-P2 | 65000 65020 | show bgp, traceroute | SC-P1 | LP, soft clear | A |
| TC-POL-03 | REQ-09 | P1 | FX-BASE | TC-PEER-01 | đặt SC-PA, traceroute hai chiều | bất đối xứng theo 11 | 2 traceroute | SC-P1 | LP R7 | A |
| TC-POL-04 | REQ-09 | P1 | FX-BASE | TC-PEER-01 | đặt SC-P0 | đi Tier 1 | log | SC-P1 | shutdown hai đầu | A |
| TC-FO-01 | REQ-09 | P0 | FX-BASE | TC-POL-01 | ping 0.2s; SC-P3 rồi SC-P4 | fallback trong ~10s; quay lại L04 | ping seq, BGP log | cable L04 on, SC-P1 | timer | A |

Ma trận TC-E2E-01 (mỗi ô một chiều):

| từ \ đến | PC1 | PC2 | PC3 | PC4 |
|---|---|---|---|---|
| PC1 | — | 1 | 2 | 3 |
| PC2 | 4 | — | 5 | 6 |
| PC3 | 7 | 8 | — | 9 |
| PC4 | 10 | 11 | 12 | — |

## VPN (TS-VPN, conditional)

Suite dựng FX-VPN một lần; TC-VPN-01, 02, 04 dùng chung tunnel; TC-VPN-03 chạy cuối.

| ID | Req | Pri | Fixture | Cần trước | Action (kèm setup riêng) | Expected | Evidence | Restore | Diagnosis | Owner |
|---|---|---|---|---|---|---|---|---|---|---|
| TC-VPN-01 | REQ-14 | P1 | FX-VPN | TC-E2E-01 | tunnel state, route outer/inner, ping PC1-PC3 | thông qua gre-vpn | ip -d, ip route get | - | static, MTU | B |
| TC-VPN-02 | REQ-14 | P1 | FX-VPN | TC-VPN-01 | capture 20 gói L04 + SA counter trước/sau | chỉ ESP, counter tăng, không thấy payload | tóm tắt capture, xfrm | - | policy, SPI, sai link | B |
| TC-VPN-04 | REQ-14 | P2 | FX-VPN | TC-VPN-01 | đặt SC-VPN-TRANSIT, capture L03 hoặc L05 | ESP đi Tier 1 | route, capture, counter | SC-VPN-PEER | route-map | B |
| TC-VPN-03 | REQ-14 | P1 | FX-BASE | TC-E2E-01 | VPN off: route và capture trên path thực | thông, không còn gre/SA | route, ip xfrm | - | route sót | B |

## Multicast (TS-MC)

Suite giữ sender và membership giữa các test; chỉ teardown cuối suite. Profile tài nguyên: `multicast`.

| ID | Req | Pri | Fixture | Cần trước | Action (kèm setup riêng) | Expected | Evidence | Restore | Diagnosis | Owner |
|---|---|---|---|---|---|---|---|---|---|---|
| TC-MC-08 | REQ-10 | P0 | FX-BASE | TC-BGP-01 | so RPF 9 router với ma trận ở 13, cho RP và TV-R5 | khớp; PIM neighbor có | show ip rpf, pim neighbor | - | static 10.2/16, PIM | B |
| TC-MC-01 | REQ-10 | P0 | FX-MC | TC-MC-08 | M1 | PC3 nhận | mroute, seq | - | 13 debug | B |
| TC-MC-02 | REQ-10 | P0 | FX-MC | TC-MC-01 | PC4 join (M2) | PC3, PC4 nhận | mroute R7 | PC4 leave | IGMP R9 | B |
| TC-MC-03 | REQ-10 | P0 | FX-MC | TC-MC-01 | PC1, PC2, PC4 join (M3) | 4 receiver | 4 log | chỉ còn PC3 | RPF R2 | B |
| TC-MC-04 | REQ-10 | P1 | FX-MC | TC-MC-01 | PC4 join rồi leave (M4) | prune tới R9, PC3 không gián đoạn | mroute R9 | - | IGMP timer | B |
| TC-MC-05 | REQ-11 | P0 | FX-MC | TC-MC-01 | A: TV-R5-ALT. B: tắt TV, đổi sang TV-R4 rồi TV-R6 | nhận từ S mới, receiver không đổi; ghi từng pha | log S, mroute, thời gian | TV-R5 (tắt, đổi NIC, boot) | FHR, tv0 | B |
| TC-MC-06 | REQ-10 | P2 | FX-MC | TC-MC-01 | receiver leave hết (M6) | không forward xuống | counters | PC3 join | join sót | B |
| TC-MC-07 | REQ-10 | P1 | FX-MC | TC-MC-01 | đổi SC-P0, P1, P2 (M7) | cây giữ nguyên | mroute trước/sau | SC-P1 | RPF | B |

## QoS (TS-QOS)

Profile A/B và ngưỡng: [14](protocols/14_QOS_DESIGN.md). Mỗi test tự đặt cấu hình shaper nó cần.

| ID | Req | Pri | Fixture | Cần trước | Action (kèm setup riêng) | Expected | Evidence | Restore | Diagnosis | Owner |
|---|---|---|---|---|---|---|---|---|---|---|
| TC-QOS-01 | REQ-12 | P0 | FX-QOS-Q1 | TC-E2E-01 | E0, E1 | đường ≥ 3×C | report | gỡ qdisc | CPU, offload | B |
| TC-QOS-09 | REQ-12 | P0 | FX-QOS-Q1 | TC-QOS-01 | áp HTB, gửi ngắn từng flow và chờ BGP/OSPF | counter tăng đúng class; BGP ở control | tc -s | gỡ qdisc | thứ tự filter | B |
| TC-QOS-02 | REQ-12 | P0 | FX-QOS-Q1 | TC-QOS-01 | E2 | 4 flow, không mất | report | dừng client | đường đi, bind | B |
| TC-QOS-03 | REQ-13 | P0 | FX-QOS-Q1 | TC-QOS-02 | SC-Q1-OFF (QOS-BASE), profile A, 5 lần | VALID theo tiêu chí congestion; ghi ảnh hưởng | report, tc -s, CPU | gỡ qdisc | thiếu offered | B |
| TC-QOS-04 | REQ-13 | P0 | FX-QOS-Q1 | TC-QOS-09 | SC-Q1-ON (QOS-HTB), profile A, 5 lần | ngưỡng A | report, tc -s | gỡ qdisc | filter | B |
| TC-QOS-08 | REQ-13 | P0 | FX-QOS-Q1 | TC-QOS-09 | profile B trên BASE và HTB, 5 lần mỗi loại | HTB đạt ngưỡng B | report, counter | gỡ qdisc | overhead, borrowing | B |
| TC-QOS-05 | REQ-13 | P1 | FX-QOS-Q1 | TC-QOS-04 | đặt SC-P1, SC-Q2-OFF/ON | như 03/04 tại R2; F4 không cạnh tranh | report | SC-P2 | path | B |
| TC-QOS-06 | REQ-13 | P2 | FX-QOS-Q1 | TC-QOS-04 | HTB, bật/tắt F3, F4 | F1/F2 ổn định, có borrowing | time series | gỡ qdisc | ceil | B |
| TC-QOS-07 | REQ-07 | P1 | FX-QOS-Q1 | TC-QOS-09 | quá tải, theo dõi neighbor + ping | adjacency giữ nguyên | log | gỡ qdisc | control class | B |
| TC-QOS-10 | REQ-13 | P2 | FX-QOS-Q1 | TC-QOS-04 | QOS-HTB-FQ (optional) | so jitter/loss với HTB | report | gỡ qdisc | fq_codel | B |

## Reproducibility, offline, resource (TS-SYS)

| ID | Req | Pri | Fixture | Cần trước | Action (kèm setup riêng) | Expected | Evidence | Restore | Diagnosis | Owner |
|---|---|---|---|---|---|---|---|---|---|---|
| TC-REP-01 | NFR-02 | P1 | FX-LAB | TC-E2E-01 | máy thứ hai theo 16 | core test PASS | manifest | - | local config | B |
| TC-REP-02 | NFR-06 | P1 | FX-LAB | - | provision và deploy lần hai | không thay đổi | dry-run diff | - | so state | A |
| TC-OFF-01 | NFR-01 | P0 | FX-BASE | TC-E2E-01 | ngắt mạng host, chạy demo 17 | đủ bước | log | bật mạng sau khi stop | phụ thuộc còn sót | A+B |
| TC-RES-01 | NFR-03 | P0 | FX-LAB | TC-BOOT-03 | đo RAM idle, overhead khi 1 rồi 14 VM | còn ≥ 1.5 GiB | số đo | - | profile | B |
| TC-RES-02 | NFR-03 | P1 | FX-LAB | - | đo disk tăng sau nhiều lần lab | ≥ 8 GiB trống | kích thước VDI | - | log, apt | B |
