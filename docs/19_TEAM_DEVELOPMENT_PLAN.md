# 19 — Team development plan

## Phân công

| Member A | Member B |
|---|---|
| VirtualBox, golden, management, bootstrap | Test framework, evidence, resource monitor |
| SSH executor, config assembly, deploy | Traffic profiles, multicast |
| IP, RIP, OSPF, BGP, peering | QoS, đo hiệu năng, VPN |

B nhận test framework để làm được ngay khi chưa có VM. Task chi tiết: [A](MEMBER_A_TASKS.md), [B](MEMBER_B_TASKS.md). Ownership: [AGENTS.md](../AGENTS.md). Interface và schema: [SHARED_CONTRACT](SHARED_CONTRACT.md). Git: [CONTRIBUTING](../CONTRIBUTING.md). Việc chung: review, integration, tài liệu, demo; mỗi người giải thích được phần của người kia.

Branch thiết kế hiện tại là `feature/architecture` trên GitHub; các branch khác tạo khi bắt đầu task.

## Integration checkpoints

| CP | Output A | Output B | Joint acceptance | Blocking | Evidence | Exit |
|---|---|---|---|---|---|---|
| CP0 Architecture freeze | contract, CSV | review, câu hỏi | TC-TOP-01 (review tay) | B chưa duyệt | PR review | merge `feature/architecture` |
| CP1 Environment | guest audit, chỗ đặt | audit laptop B | TC-ENV-01..03 | quyền boot, tải gói | tóm tắt sạch | hai máy đủ điều kiện hoặc có profile |
| CP2 Golden | golden + checksum | kiểm pimd, iperf, tc | TC-ENV-04, TC-BOOT-01..04 | thiếu gói, NIC 5 | log | B import được |
| CP3 Management | provision, bootstrap | runner chạy live đầu tiên | TC-MGMT-01, TC-REP-02 | DHCP, RAM | run manifest | 14 VM SSH được |
| CP4 Baseline routing | IP, IGP, BGP | suite routing trong runner | TC-IP-01, TC-IP-02, TC-E2E-01 | cấu hình | RIB, traceroute | mốc 7 |
| CP5 BGP policy | peering, failover | evidence | TC-POL-01..04, TC-FO-01 | — | BGP table | đường đúng scenario |
| CP6 Multicast | static RPF, deploy fragment | PIM, sender/receiver | TC-MC-*, chạy lại E2E | pimd | mroute, log | mốc 9 |
| CP7 QoS | scenario đường đi | shaper, đo | TC-QOS-*, chạy lại MC | CPU, sch_htb | counter, report | mốc 10 |
| CP8 VPN (nếu xác nhận) | tích hợp deploy | tunnel, IPsec | TC-VPN-* | giảng viên | capture, SA | mốc 8 đủ |
| CP9 Full integration | regression | regression máy B | mọi P0, TC-REP-01 | lệch máy | summary | hai máy PASS core |
| CP10 Offline demo | tổng duyệt | tổng duyệt | TC-OFF-01 | — | video, log | sẵn sàng |

VPN (CP8) có thể làm ngay sau CP5 nếu đã được xác nhận; số thứ tự không phải thứ tự bắt buộc. Lịch và đồ thị dependency: [20](20_IMPLEMENTATION_ROADMAP.md).

## Hai coding agent

Mỗi agent đọc AGENTS.md và contract, làm một task ID trên branch riêng, chỉ sửa thư mục của owner. Đổi interface chung bằng PR riêng. Không đoán trạng thái máy bên kia.
