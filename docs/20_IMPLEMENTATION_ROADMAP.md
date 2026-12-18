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

## Dependency DAG

```mermaid
graph LR
  P1 --> G{quyết định: tải gói, ổ đĩa}
  G --> P2 --> P3 --> P4 --> P5
  P5 --> P6
  P5 --> P7
  P5 --> P8
  P6 --> P9
  P7 --> P9
  P8 --> P9 --> P10
```

**Critical path:** quyết định → P2 → P3 → P4 → P5 → P8 → P9 → P10. P2 có bất định lớn nhất; nên làm sớm TC-ENV-02/03/04.

## Điều kiện vào Phase 2

1. Quyết định có cho tải gói khi dựng golden (hoặc guest audit cho thấy đã có đủ).
2. Chọn ổ đặt golden và clone.
3. Cả hai duyệt CSV, 05, 06 (CP0).
4. Đã chạy guest audit offline, hoặc chấp nhận Phase 2 bắt đầu bằng việc đó.
