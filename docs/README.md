# Tài liệu thiết kế

**Người mới:** đọc [START_HERE](START_HERE.md). Phối hợp: [TEAM_HANDOFF](TEAM_HANDOFF.md), [SHARED_CONTRACT](SHARED_CONTRACT.md), [việc của Member A](MEMBER_A_TASKS.md), [việc của Member B](MEMBER_B_TASKS.md), prompt cho coding agent ở [prompts/](prompts/). Review: [PHASE_1_2_REVIEW](PHASE_1_2_REVIEW.md).

Trạng thái: **thiết kế (Phase 1)**. Chưa triển khai, chưa có kết quả test. Đọc theo thứ tự.

| # | Tài liệu | Nội dung |
|---|---|---|
| 01 | [Requirements](requirements/01_PROJECT_REQUIREMENTS.md) | yêu cầu, ràng buộc, câu hỏi |
| 02 | [Grading checklist](requirements/02_GRADING_CHECKLIST.md) | traceability theo mốc |
| 03 | [System architecture](architecture/03_SYSTEM_ARCHITECTURE.md) | các lớp, workflow |
| 04 | [Network topology](architecture/04_NETWORK_TOPOLOGY.md) | thiết bị, link, scenario |
| 05 | [IP addressing](architecture/05_IP_ADDRESSING_PLAN.md) | **nguồn chuẩn IP** |
| 06 | [Interface mapping](architecture/06_INTERFACE_MAPPING.md) | **nguồn chuẩn NIC** |
| 07 | [Resource budget](architecture/07_RESOURCE_BUDGET.md) | RAM, disk, guardrail |
| 08 | [Management network](architecture/08_MANAGEMENT_NETWORK.md) | SSH, identity |
| 09 | [IGP](protocols/09_IGP_DESIGN.md) | RIP, OSPF |
| 10 | [BGP](protocols/10_BGP_DESIGN.md) | eBGP, iBGP, filter |
| 11 | [Peering policy](protocols/11_PEERING_POLICY.md) | scenario P0–P4 |
| 12 | [VPN](protocols/12_VPN_DESIGN.md) | conditional |
| 13 | [Multicast](protocols/13_MULTICAST_DESIGN.md) | PIM-SM, ASM |
| 14 | [QoS](protocols/14_QOS_DESIGN.md) | HTB, thí nghiệm |
| 15 | [Automation](deployment/15_AUTOMATION_DESIGN.md) | CLI PLANNED |
| 16 | [Reproducibility](deployment/16_REPRODUCIBILITY.md) | máy thứ hai |
| 17 | [Offline demo](deployment/17_OFFLINE_DEMO.md) | kịch bản |
| 18 | [Test plan](18_TEST_PLAN.md) | test ID |
| 19 | [Team plan](19_TEAM_DEVELOPMENT_PLAN.md) | phân công |
| 20 | [Roadmap](20_IMPLEMENTATION_ROADMAP.md) | phase, DAG |

Phụ trợ: [Decision log](DECISION_LOG.md), [Open questions](OPEN_QUESTIONS.md), [Design review](DESIGN_REVIEW.md).

## Source of truth

| Dữ liệu | Chuẩn | Bản suy ra |
|---|---|---|
| Địa chỉ IP | 05 | [addressing.csv](../topology/addressing.csv) |
| NIC mapping | 06 | [interfaces.csv](../topology/interfaces.csv) |
| Thiết bị, link | [devices.csv](../topology/devices.csv), [links.csv](../topology/links.csv) | bảng ở 04 |
| Scenario | [scenarios.csv](../topology/scenarios.csv) | bảng ở 11, 12, 13, 14 |
| TV profile, QoS class, service, resource profile | [tv_profiles](../topology/tv_profiles.csv), [qos_classes](../topology/qos_classes.csv), [services](../topology/services.csv), [resource_profiles](../topology/resource_profiles.csv) | bảng ở 07, 13, 14 |

Sửa một bên thì sửa bên kia trong cùng PR.

## Nhãn

`[REQUIREMENT]` đề bài · `[VERIFIED]` đã xác minh · `[DESIGN DECISION]` · `[ASSUMPTION]` · `[PENDING VERIFICATION]` (`[PENDING]`) · `[OPTIONAL]`.

Tham chiếu chuẩn để đọc thêm (theo hiểu biết, chưa mở lại khi viết): RFC 2453 (RIPv2), RFC 2328 (OSPFv2), RFC 4271 (BGP-4), RFC 7761 (PIM-SM), RFC 3376 (IGMPv3), RFC 1918, RFC 2365 (239/8).
