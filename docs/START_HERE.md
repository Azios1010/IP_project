# Start here

Đọc 10–15 phút. Chưa cần đọc hết các tài liệu khác.

## Bài toán

Môn Thiết kế mạng IP, nhóm 2 người: dựng mạng 3 AS trên VirtualBox, demo offline.

| Mốc điểm | Nội dung |
|---|---|
| 7 | 3 AS, mỗi AS 3 router, IGP + BGP, 4 PC ping nhau |
| 8 | Direct peering giữa 2 ISP + BGP policy; VPN (đề chưa mô tả) |
| 9 | Internet TV bằng multicast, nguồn thay đổi được |
| 10 | 4 flow iperf đồng thời, bảo đảm băng thông PC1→PC3 và PC2→PC4 |

## Kiến trúc

```mermaid
graph LR
  subgraph ISP1["ISP1 AS65010 RIPv2"]
    PC1 --- R1 --- R2 --- R3 --- PC2
  end
  subgraph T1["Tier 1 AS65000 OSPF + iBGP"]
    R4 --- R5 --- R6
    R5 --- TV
  end
  subgraph ISP2["ISP2 AS65020 OSPF"]
    PC3 --- R8 --- R7 --- R9 --- PC4
  end
  R2 --- R4
  R6 --- R7
  R2 -. peering .- R7
```

Công nghệ dự kiến (chưa kiểm chứng trên guest): Ubuntu 20.04, FRRouting, PIM-SM ASM (RP ở R5), Linux HTB, GRE over IPsec (tạm), CLI Python `ipnet`.

## Trạng thái

**Đã có:** tài liệu thiết kế, CSV đặc tả, contract làm việc nhóm. **Chưa có:** code, VM, cấu hình, kết quả test. Guest chưa được audit đầy đủ.

## Repository

| Thư mục | Nội dung |
|---|---|
| `topology/` | dữ liệu chuẩn (CSV) |
| `docs/` | thiết kế ([mục lục](README.md)) |
| `scripts/`, `configs/`, `tests/` | chỗ cho code, hiện trống |
| `results/` | evidence (chỉ bản sạch được commit) |

Tài liệu thiết kế nằm ở branch `feature/architecture` cho tới khi merge vào `main`.

## Đường đọc

| Member A (hạ tầng, routing) | Member B (dịch vụ, testing) |
|---|---|
| file này | file này |
| [SHARED_CONTRACT](SHARED_CONTRACT.md) | [SHARED_CONTRACT](SHARED_CONTRACT.md) |
| [MEMBER_A_TASKS](MEMBER_A_TASKS.md) | [MEMBER_B_TASKS](MEMBER_B_TASKS.md) |
| [06](architecture/06_INTERFACE_MAPPING.md), [08](architecture/08_MANAGEMENT_NETWORK.md), [09](protocols/09_IGP_DESIGN.md), [10](protocols/10_BGP_DESIGN.md), [11](protocols/11_PEERING_POLICY.md) | [13](protocols/13_MULTICAST_DESIGN.md), [14](protocols/14_QOS_DESIGN.md), [12](protocols/12_VPN_DESIGN.md), [18](18_TEST_PLAN.md) |

Trạng thái bàn giao: [TEAM_HANDOFF](TEAM_HANDOFF.md).

**A làm:** VirtualBox, management, bootstrap, SSH, config, IP, RIP/OSPF/BGP, peering. **B làm:** test framework, evidence, multicast, QoS, VPN, đo đạc.

## Không tự ý đổi

Topology, IP, ASN, scenario ID, test ID, CLI, schema, file contract ([§7](SHARED_CONTRACT.md)).

## Làm việc với coding agent

1. Clone repo, `git switch feature/architecture` (hoặc `main` sau khi đã merge).
2. Mở agent tại thư mục repo.
3. Dán prompt: [Member A](prompts/00_MEMBER_A_START.md) hoặc [Member B](prompts/00_MEMBER_B_START.md). Agent đọc [AGENTS.md](../AGENTS.md).
4. Làm từng task ID, mỗi task một branch, PR để người kia review ([CONTRIBUTING](../CONTRIBUTING.md)).

## Chưa được phép (nếu chưa hỏi người dùng)

Tải/cài gói, tạo/boot/xóa VM, đổi cấu hình VirtualBox hay mạng host, sửa lab cũ, push/merge.
