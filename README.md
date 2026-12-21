# IP Network Design Lab

Thiết kế và demo offline một mạng nhiều Autonomous System trên VirtualBox. Bài tập lớn môn **Thiết kế mạng IP**, nhóm 2 người.

> **Trạng thái:** giai đoạn thiết kế. Chưa có code, máy ảo hay kết quả test. Chưa giao thức nào được chạy.

## Mục tiêu

3 AS (2 ISP, 1 Tier 1), 9 router, 4 PC, 1 TV server; IGP + BGP; direct peering có policy; multicast Internet TV với nguồn thay đổi được; QoS bảo đảm băng thông; VPN (yêu cầu đang chờ làm rõ).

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

Công nghệ dự kiến: Oracle VirtualBox, Ubuntu 20.04, FRRouting, PIM-SM, Linux Traffic Control (HTB), GRE over IPsec (tạm), Python.

## Mốc điểm

| Mốc | Nội dung | Trạng thái |
|---|---|---|
| 7 | Topology, IGP, BGP, ping | đã thiết kế |
| 8 | Peering, BGP policy, VPN | đã thiết kế (VPN tạm) |
| 9 | Multicast | đã thiết kế |
| 10 | QoS | đã thiết kế |

## Bắt đầu

1. [docs/START_HERE.md](docs/START_HERE.md)
2. [docs/TEAM_HANDOFF.md](docs/TEAM_HANDOFF.md)
3. [docs/SHARED_CONTRACT.md](docs/SHARED_CONTRACT.md)
4. [docs/MEMBER_A_TASKS.md](docs/MEMBER_A_TASKS.md) hoặc [docs/MEMBER_B_TASKS.md](docs/MEMBER_B_TASKS.md)
5. [Mục lục tài liệu](docs/README.md)

Chưa có lệnh nào để chạy lab. CLI `ipnet` mới được thiết kế.

## Cấu trúc

| Thư mục | Nội dung |
|---|---|
| `docs/` | yêu cầu, kiến trúc, giao thức, triển khai, prompt |
| `topology/` | đặc tả CSV (nguồn chuẩn) |
| `configs/`, `scripts/`, `tests/` | chỗ cho implementation |
| `results/` | chỉ evidence đã làm sạch |
| `report/` | báo cáo |

## Quy trình

Feature branch → Pull Request → review chéo → `main`. Xem [CONTRIBUTING.md](CONTRIBUTING.md), [AGENTS.md](AGENTS.md).

## Giới hạn đã biết

- Phần mềm trong guest chưa được xác minh; NIC thứ 5 chưa thử.
- 14 VM trên laptop ~16 GiB RAM là sát giới hạn.
- Một PIM domain xuyên 3 AS là đơn giản hóa so với Internet thật.
- VM image không nằm trong repository.

## Đích demo

Chạy toàn bộ trên một laptop, không cần Internet: [kịch bản demo](docs/deployment/17_OFFLINE_DEMO.md).
