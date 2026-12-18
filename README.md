# Thiết kế mạng IP — bài tập lớn (IP_prj)

Project nhóm 2 người.

> **Trạng thái:** chưa triển khai. Chưa xác minh đầy đủ khả năng của guest OS. Chưa có kết quả test thực tế.

## Mục tiêu

Thiết kế, triển khai và demo offline một mạng IP nhiều Autonomous System.

| Thành phần | Yêu cầu |
|---|---|
| Autonomous System | 3 AS: 2 ISP và 1 Tier 1 làm trung gian |
| Router | 9 (mỗi AS 3 router) |
| Đầu cuối | 4 PC (mỗi ISP kết nối 2 mạng Home/Office) |
| Server | 1 Internet TV Server thuộc Tier 1 (vị trí kết nối chưa quyết định) |
| IGP | ISP 1: RIP; ISP 2: OSPF; Tier 1: OSPF |
| EGP | BGP giữa các AS |
| Peering | Direct peering giữa hai ISP và BGP policy |
| VPN | **Đang chờ xác nhận yêu cầu chi tiết** |
| Multicast | Internet TV, nguồn phát không biết trước và có thể thay đổi |
| QoS | 4 luồng iperf đồng thời: PC1→PC3, PC2→PC4, R2→R7, R4→R6; đảm bảo băng thông cho PC1→PC3 và PC2→PC4 |
| Khác | Demo offline; tái tạo được trên laptop thứ hai qua Git |

## Môi trường dự kiến

Oracle VirtualBox trên Windows. Guest OS và routing software sẽ chốt sau khi xác minh guest. VM image không nằm trong repository.

## Cấu trúc repository

| Thư mục | Nội dung |
|---|---|
| `docs/requirements/` | Yêu cầu đề bài |
| `docs/architecture/` | Thiết kế tổng thể |
| `docs/protocols/` | Giải thích giao thức |
| `docs/deployment/` | Cách dựng môi trường |
| `docs/defense/` | Ghi chú ôn tập và bảo vệ |
| `topology/` | Mô tả topology |
| `configs/` | Cấu hình router, host, service |
| `scripts/` | virtualbox, deployment, routing, multicast, vpn, qos |
| `tests/` | connectivity, routing, peering, multicast, qos |
| `results/` | Kết quả test (`results/raw/` không commit) |
| `report/` | Báo cáo |

Quy tắc làm việc: [AGENTS.md](AGENTS.md), [CONTRIBUTING.md](CONTRIBUTING.md).

## Các phase dự kiến

| Phase | Nội dung | Trạng thái |
|---|---|---|
| 0 | Audit môi trường (báo cáo lưu local, không commit) | Đã xong; guest audit chưa làm |
| 0.6 | Kiểm tra an toàn Git, khởi tạo repository | Đã xong |
| 1 | Xác minh guest, thiết kế topology và IP plan | Chưa |
| 2 | Base VM và 14 máy ảo | Chưa |
| 3 | IP, RIP, OSPF, BGP | Chưa |
| 4 | Peering policy và VPN | Chưa |
| 5 | Multicast | Chưa |
| 6 | QoS | Chưa |
| 7 | Kiểm thử tổng thể, báo cáo, chuẩn bị bảo vệ | Chưa |
