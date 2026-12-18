# 02 — Grading checklist và traceability

Mục tiêu: mỗi yêu cầu có người làm, cách kiểm chứng và bằng chứng. Mốc cao hơn phải chạy lại test của mốc thấp hơn (regression). Test chi tiết ở [18](../18_TEST_PLAN.md). "A"/"B" là thành viên ([19](../19_TEAM_DEVELOPMENT_PLAN.md)).

Trạng thái: **DESIGNED** = có thiết kế, chưa triển khai. Không mục nào PASS.

## Traceability matrix

| Req | Mô tả ngắn | Mốc | Thành phần | Cấu hình | Test | Bằng chứng | Acceptance | Status | Phụ thuộc |
|---|---|---|---|---|---|---|---|---|---|
| REQ-01 | 3 AS | 7 | VBox intnet, BGP | A | TC-TOP-01 | links, `show bgp summary` | 3 ASN, ISP không nối trực tiếp khi P0 | DESIGNED | base VM |
| REQ-02 | 9 router đúng topology | 7 | provisioner | A | TC-TOP-02 | showvminfo | Khớp links.csv | DESIGNED | NIC 5 |
| REQ-03 | IGP | 7 | ripd, ospfd | A | TC-RIP-01, TC-OSPF-01 | route, neighbor | Neighbor FULL, route đủ | DESIGNED | FRR |
| REQ-04 | BGP | 7 | bgpd | A | TC-BGP-01..04 | `show bgp` | 6 session Established khi có peering (5 ở P0) | DESIGNED | REQ-03 |
| REQ-05 | 4 LAN/PC | 7 | PC netplan | A | TC-IP-01 | `ip addr` | 4 LAN đúng | DESIGNED | base |
| REQ-06 | IP plan | 7 | renderer | A | TC-IP-01, TC-IP-02 | bảng địa chỉ | Khớp 05, không trùng | DESIGNED | — |
| REQ-07 | PC ping nhau | 7 | toàn mạng | A | TC-E2E-01 | ma trận 12 chiều, traceroute | 12/12 thành công, đúng đường | DESIGNED | REQ-03,04 |
| REQ-08 | Direct peering | 8 | eBGP R2–R7 | A | TC-PEER-01 | summary, path | Session lên/xuống theo scenario | DESIGNED | REQ-04 |
| REQ-09 | BGP policy | 8 | route-map, LOCAL_PREF | A | TC-POL-01..04, TC-FO-01 | `show bgp 10.3.0.0/16`, traceroute | Đường đúng bảng ở 11 | DESIGNED | REQ-08 |
| REQ-14 | VPN | 8 | GRE/IPsec | B | TC-VPN-01..04 | tunnel, capture ESP | LAN1↔LAN3 qua tunnel, mã hóa | DESIGNED (conditional) | Q1, công cụ |
| REQ-10 | Multicast TV | 9 | pimd, IGMP | B | TC-MC-01..04, 06, 08 | mroute, receiver log | Receiver nhận stream | DESIGNED | pimd |
| REQ-11 | Nguồn thay đổi | 9 | ASM + RP | B | TC-MC-05 | (S,G) mới | Receiver không đổi cấu hình | DESIGNED | REQ-10 |
| REQ-12 | 4 flow iperf | 10 | iperf | B | TC-QOS-01, 02, 09 | report phía receiver | 4 flow đồng thời đúng đường | DESIGNED | iperf |
| REQ-13 | Bảo đảm F1, F2 | 10 | tc HTB | B | TC-QOS-03..08, 10 | BASE so HTB, class counters, bằng chứng congestion | Profile A và B ở 14 | DESIGNED | `sch_htb` |
| NFR-01 | Offline | tất cả | host-only mgmt | A | TC-OFF-01 | chạy khi ngắt mạng | Demo đủ | DESIGNED | base đủ gói |
| NFR-02 | Tái tạo | — | repo + base | A+B | TC-REP-01 | log deploy máy 2 | Test core PASS | DESIGNED | máy 2 |
| NFR-03 | Tài nguyên | — | profiles | A | TC-RES-01 | đo RAM/disk | Trong guardrail | DESIGNED | đo thật |
| NFR-04 | Không secret | — | .gitignore, review | A+B | TC-ENV-05 | scan | 0 secret | DESIGNED | — |
| NFR-05 | Giải thích được | — | tài liệu, hỏi đáp chéo | A+B | hỏi đáp chéo (không có TC tự động) | ghi chú docs/defense | mỗi người giải thích được phần của người kia | DESIGNED | — |
| NFR-06 | Idempotent, an toàn VM ngoài project | — | ownership check | A | TC-REP-02, TC-MGMT-01, TC-BOOT-01..04 | dry-run diff | lần chạy hai không đổi gì | DESIGNED | automation |

## Checklist theo mốc

- **7 điểm:** REQ-01..07. Gate: TC-E2E-01 PASS ở SC-P0.
- **8 điểm:** mốc 7 + REQ-08, 09, 14. Gate: chạy lại TC-E2E-01 ở SC-P1 và SC-P2.
- **9 điểm:** mốc 8 + REQ-10, 11. Gate: TC-E2E-01 và TC-POL sau khi bật PIM.
- **10 điểm:** mốc 9 + REQ-12, 13. Gate: chạy lại connectivity và multicast **khi shaper đang bật** (control traffic không được starve).
