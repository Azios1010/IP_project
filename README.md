# IP Network Design Lab

Thiết kế và demo offline một mạng nhiều Autonomous System cho bài tập lớn môn **Thiết kế mạng IP**. Bản demo chạy trên VMware Workstation với 14 VM Ubuntu Server.

[Lệnh demo Markdown](LENH_DEMO_TREN_VM.md) · [Lệnh demo Word](LENH_DEMO_TREN_VM.docx) · [Sơ đồ đầy đủ địa chỉ IP](docs/architecture/SO_DO_MANG_IP.png) · [Dựng lab và SSH](docs/deployment/VMWARE_LAB.md) · [Kết quả đo](HUONG_DAN_DEMO_7_10_DIEM.md)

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

Ubuntu 20.04, FRRouting, PIM-SM, Linux Traffic Control (HTB) và GRE over IPsec. Topology CSV dùng chung cho công cụ triển khai VirtualBox của nhóm và bản VMware.

## Mốc điểm

| Mốc | Nội dung | Trạng thái |
|---|---|---|
| 7 | Topology, IGP, BGP, ping | 120/120 kiểm tra SC-P0 trên VMware |
| 8 | Peering, BGP policy, VPN | Qua 6 kịch bản BGP và bắt được ESP trên hai tuyến |
| 9 | Multicast | 4 PC nhận đồng thời, TV đổi IP và chuyển LAN nguồn |
| 10 | QoS | Đo FIFO so với HTB trên Tier 1 và peering |

## Bắt đầu

1. [docs/START_HERE.md](docs/START_HERE.md)
2. [docs/TEAM_HANDOFF.md](docs/TEAM_HANDOFF.md)
3. [docs/SHARED_CONTRACT.md](docs/SHARED_CONTRACT.md)
4. [docs/MEMBER_A_TASKS.md](docs/MEMBER_A_TASKS.md) hoặc [docs/MEMBER_B_TASKS.md](docs/MEMBER_B_TASKS.md)
5. [Mục lục tài liệu](docs/README.md)

Xem [quy trình VMware](docs/deployment/VMWARE_LAB.md) để dựng bản demo, hoặc [lệnh console và SSH](LENH_DEMO_TREN_VM.md) để kiểm tra các VM đã cấu hình.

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
