# 20 — Implementation roadmap

Effort là **ESTIMATED, độ tin cậy thấp**: dựa trên quy mô thiết kế (14 VM, 5 giao thức), chưa có số đo tốc độ trên môi trường này. Đơn vị giờ. **AI** = agent viết và chạy (gồm chờ VM); **HV** = người kiểm tra; **ID** = tích hợp/debug; **L** = học và chuẩn bị bảo vệ.

| Phase | Objective | Input | Tasks | Artifacts | Owner | AI / HV / ID / L |
|---|---|---|---|---|---|---|
| 1 | Thiết kế | đề, audit | docs, CSV | thư mục docs | A+B | xong / 3–5 duyệt / 0 / 4 |
| 2 | Guest verify + golden | quyết định tải gói, chỗ đặt clone | audit guest, TC-ENV, dựng golden, khử thông tin | golden-v1, checksum | A (B kiểm pimd/tc) | 1–3 / 2 / 2–4 / 1 |
| 3 | Provisioning + mgmt | golden | provisioner, NIC, bootstrap, stop/start | scripts | A | 2–4 / 2 / 3–6 / 1 |
| 4 | Topology + addressing | Phase 3 | netplan, firewall mgmt | 14 VM có IP | A | 1–2 / 1 / 1–3 / 2 |
| 5 | RIP, OSPF, BGP | Phase 4 | templates, deploy, E2E | **mốc 7** | A | 1–3 / 2 / 3–6 / 4 |
| 6 | Peering + VPN | Phase 5, Q1 | policy, failover, tunnel | **mốc 8** | A (peering), B (VPN) | 1–3 / 2 / 2–5 / 3 |
| 7 | Multicast | Phase 5 | PIM, sender/receiver, test | **mốc 9** | B | 1–3 / 2 / 3–8 / 4 |
| 8 | QoS | Phase 5 | HTB, đo, phân tích | **mốc 10** | B | 1–3 / 3 / 3–8 / 3 |
| 9 | Integration, reproducibility, demo | 6–8 | regression, máy 2, tổng duyệt | demo script | A+B | 1–2 / 4 / 3–6 / 2 |
| 10 | Báo cáo, bảo vệ | evidence | viết, hỏi đáp chéo | report | A+B | 1–2 / 4 / 0 / 6–10 |

## Tiêu chí, rủi ro, recovery

| Phase | Dependencies | Acceptance | Exit | Risk | Recovery | Song song với |
|---|---|---|---|---|---|---|
| 2 | phép tải gói, disk | TC-ENV-01..04 | golden snapshot | thiếu FRR/pimd; NIC 5 | phương án 06; đổi base | B viết test framework |
| 3 | 2 | TC-MGMT-01, TC-REP-02 | 14 clone boot | RAM/disk | profile nhỏ | B thử pimd/tc 4 VM |
| 4 | 3 | TC-IP, TC-TOP, TC-MGMT | link thông | MAC/netplan | console, sửa template | — |
| 5 | 4 | TC-BGP, TC-E2E | P0 thông | policy sai | rollback config | B viết template PIM/tc |
| 6 | 5 | TC-POL, FO, VPN | P0–P4 | VPN thiếu công cụ | GRE + xfrm manual | 7, 8 |
| 7 | 5 | TC-MC | đổi nguồn OK | RPF qua default | static 10.2/16 ở access router | 6 |
| 8 | 5 | TC-QOS-01..05 | số liệu lặp lại được | NEM/CPU dao động | giảm C, lặp thêm | 6 |
| 9 | 6,7,8 | TC-OFF-01, TC-REP-01 | tổng duyệt 2 lần | máy 2 khác | resource profile | 10 |
| 10 | 9 | hỏi đáp chéo | nộp | thiếu thời gian | ưu tiên mốc theo thứ tự | — |

## Dependency graph (checkpoint)

```mermaid
graph LR
  CP0 --> CP1 --> CP2 --> CP3 --> CP4 --> CP5
  CP4 --> CP6
  CP4 --> CP7
  CP5 --> CP8
  CP5 --> CP9
  CP6 --> CP9
  CP7 --> CP9
  CP8 -. nếu được xác nhận .-> CP9
  CP9 --> CP10
  CP0 --> BF["B: framework, mock, parser"] --> CP3
  BF --> BS["B: generator multicast/QoS"] --> CP6
  BS --> CP7
```

**Critical path:** CP0 → CP1 → CP2 → CP3 → CP4 → CP7 → CP9 → CP10.

## Công sức và thời gian

Các đại lượng khác nhau, **không cộng thành ngày**:

| Đại lượng | Ước lượng (tin cậy thấp) |
|---|---|
| Agent execution (gồm chờ VM) | 10–25 h |
| Người: kiểm tra, tích hợp, debug | 45–75 h cả nhóm |
| Người: học và chuẩn bị bảo vệ | 30–34 h cả nhóm |
| Song song được | framework/parser/generator của B trong CP1–CP4; CP6 với CP7 (dùng chung lab nên đo luân phiên) |
| Calendar duration | chưa biết; phụ thuộc giờ rảnh mỗi tuần trên critical path, thời gian chờ giảng viên và chuyển golden |

Effort theo task trong [MEMBER_A_TASKS](MEMBER_A_TASKS.md) và [MEMBER_B_TASKS](MEMBER_B_TASKS.md) dùng để chia việc, ước theo cách khác (từng task) nên tổng không khớp bảng trên và không phải cam kết. Chưa đặt deadline vì chưa đủ evidence.

## Điều kiện vào Phase 2

1. CP0: cả hai duyệt contract và CSV.
2. Người dùng quyết định: cho boot VM để audit; cho tải gói khi dựng golden (nếu thiếu); ổ đặt golden/clone.
