# 08 — Management network

Mục tiêu: điều khiển 14 VM từ Windows, offline, không làm sai thí nghiệm. Phạm vi thiết kế; chưa thay đổi gì.

## So sánh

| Tiêu chí | Host-only | NAT port forwarding | GuestControl |
|---|---|---|---|
| Offline | Có | Có | Có |
| Guest có Internet khi host online | **Không** | Có (rủi ro auto-upgrade) | tùy NIC |
| Cô lập L2 giữa VM | Không, cần firewall | Có | Có |
| Cần thêm trong guest | SSH | SSH | Guest Additions (chưa có) |
| Địa chỉ | IP riêng mỗi VM | 127.0.0.1:port | — |

**Chọn host-only** `[DESIGN DECISION]`: không thể ra Internet ngoài ý muốn, địa chỉ dễ nhớ. Dùng adapter host-only mặc định 192.168.56.0/24 (không phải sửa cấu hình global nếu adapter đã có). Dự phòng: NAT forwarding.

## Địa chỉ

Host .1; R1–R9 .11–.19; PC1–PC4 .21–.24; TV .31; DHCP của VirtualBox (.101–.254) chỉ dùng lúc bootstrap. Bảng chuẩn: [05](05_IP_ADDRESSING_PLAN.md).

## Cô lập `[DESIGN DECISION]`

1. mgmt0 không có gateway, không default route, không DNS.
2. Không đưa mgmt0 vào RIP/OSPF/BGP/PIM; không `redistribute connected`.
3. Firewall guest trên mgmt0: chỉ cho TCP/22 từ 192.168.56.1 và trả lời; drop còn lại, **không forward vào/ra mgmt0**.
4. Ứng dụng multicast phải bind đúng data interface.
5. iperf bind địa chỉ data (`-B`), nên management traffic không lẫn vào phép đo; QoS đặt trên interface data.

Lý do mục 3: host-only là một L2 chung, nếu không lọc thì PC có đường tắt và multicast có thể "chạy được" qua mgmt, cho kết quả giả.

## Identity và bootstrap clone

| Rủi ro | Xử lý |
|---|---|
| Trùng SSH host key | Xóa host key trong golden; sinh lại ở boot đầu |
| Trùng machine-id (kéo theo DHCP client-id) | Làm rỗng machine-id trong golden; DHCP dùng MAC làm identifier |
| Trùng MAC | Provisioner đặt MAC riêng ([06](06_INTERFACE_MAPPING.md)) |
| Hostname | Đặt theo devices.csv ở bootstrap |
| Default route qua NAT | Clone không có NAT |
| apt tự nâng cấp | Trong golden: mask apt-daily(.upgrade).timer, unattended-upgrades; tắt snap refresh, cloud-init, motd-news |
| Leak subnet mgmt | TC-MGMT-02 |

```mermaid
sequenceDiagram
  participant H as Host
  participant C as Clone
  H->>C: start (từng máy)
  C->>C: sinh machine-id, host key
  C->>H: DHCP trên mgmt0
  H->>H: tra lease theo MAC
  H->>C: SSH bằng key, đặt hostname, netplan, firewall
  H->>C: xác minh IP tĩnh, ghi known_hosts
```

## Authentication và credential

- Mỗi người tự tạo cặp ed25519 cho lab; private key ở thư mục người dùng, **không** trong repo.
- Golden chỉ chứa public key của người dựng trên máy đó; tắt password SSH sau bootstrap.
- Tài khoản lab dùng mật khẩu riêng cho lab (không dùng lại mật khẩu cá nhân); sudo NOPASSWD giới hạn cho account automation trong lab cô lập (trade-off: tiện hơn, kém an toàn; chấp nhận vì VM không có Internet).
- known_hosts riêng của project, trong `.local/` (đã ignore).

## Verification và lỗi thường gặp

TC-MGMT-01..03. Lỗi: host-only adapter bị disable; DHCP lease cũ; firewall khóa SSH (cứu bằng console).
