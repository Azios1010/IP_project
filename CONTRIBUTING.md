# Quy trình cộng tác (2 người)

## Branch

| Branch | Mục đích |
|---|---|
| `main` | Phiên bản ổn định |
| `feature/virtualbox` | Base VM, script tạo máy, NIC |
| `feature/routing` | IP, RIP, OSPF, BGP |
| `feature/peering` | Direct peering, BGP policy |
| `feature/vpn` | VPN |
| `feature/multicast` | Internet TV |
| `feature/qos` | Traffic control, đo băng thông |
| `feature/testing` | Kiểm thử |
| `feature/report` | Báo cáo |

Branch được tạo khi bắt đầu công việc tương ứng. Hợp nhất vào `main` qua Pull Request.

## Quy định

- Khi đã bắt đầu cộng tác, không commit trực tiếp lên `main`.
- Không force push.
- Không đưa VM image lên GitHub; chia sẻ riêng và ghi checksum trong `docs/deployment/`.
- Không đưa thông tin cá nhân hoặc credential lên GitHub.
- Thống nhất interface giữa các module trước khi làm: tên VM, tên interface, tên Internal Network, IP plan, AS number, định dạng file cấu hình.
- Người còn lại review trước khi merge.
- Mỗi thành viên phải tự tái tạo được môi trường trên máy mình từ repository và base image được chia sẻ.
- Trước khi commit: kiểm tra `git status` và `git diff --cached`.
