# Đặc tả golden image (A04)

Trạng thái: **đặc tả, chưa dựng, chưa kiểm chứng**. Danh sách gói sẽ chốt sau guest audit (A01). Nền: [08](../architecture/08_MANAGEMENT_NETWORK.md), [16](16_REPRODUCIBILITY.md).

VM golden tên `ipn-golden`, tạo bằng **full clone** từ VM nguồn (chỉ đọc VM nguồn), đặt trên ổ D. Mọi thao tác VM và tải gói cần người dùng cho phép.

## Gói

| Gói | Dùng cho | Ghi chú |
|---|---|---|
| openssh-server, sudo | quản trị | |
| netplan.io, iproute2, nftables | mạng, `tc`, firewall mgmt0 | |
| frr, frr-pythontools | RIP/OSPF/BGP/PIM | service **disabled** trong golden; `ipnet deploy` bật trên router |
| iperf (v2), tcpdump, traceroute, python3 | đo và kiểm chứng | Member B review |
| strongswan | VPN | chỉ khi giảng viên xác nhận |

## Stage 0: trong golden

1. Account `ipnet`, sudo NOPASSWD, mật khẩu lab chỉ dùng ở console (không ghi vào Git).
2. Chép [01-ipnet-bootstrap.yaml](../../configs/hosts/01-ipnet-bootstrap.yaml) vào `/etc/netplan/`, **xóa mọi file netplan khác**.
3. `sudo systemctl mask apt-daily.timer apt-daily-upgrade.timer unattended-upgrades motd-news.timer`; tắt snap refresh.
4. `sudo touch /etc/cloud/cloud-init.disabled`.
5. `sudo systemctl disable --now frr`; `sudo systemctl enable ssh`.
6. Service sinh lại SSH host key ở boot đầu (vì bước niêm phong xóa key): unit `oneshot` chạy `ssh-keygen -A` trước `ssh.service`.

## Stage 0b: cá nhân hóa trên từng laptop (console)

1. Thêm **public key của mình** vào `~ipnet/.ssh/authorized_keys` (thư mục 700, file 600).
2. `PasswordAuthentication no` trong `/etc/ssh/sshd_config`.
3. Niêm phong: `sudo truncate -s 0 /etc/machine-id`; `sudo rm -f /etc/ssh/ssh_host_*`; xóa shell history.
4. Shutdown, tạo snapshot `golden-local`.

Tạo key trên Windows: `ssh-keygen -t ed25519 -f $HOME\.ssh\ipnet_ed25519`. Executor chạy `BatchMode`, nên key có passphrase phải được nạp vào `ssh-agent`.

## Checklist khử thông tin trước khi chia sẻ OVA

- [ ] Không có `authorized_keys`, private key, host key
- [ ] machine-id rỗng
- [ ] Không log, apt cache, shell history, netplan cũ
- [ ] Không tài khoản hoặc mật khẩu cá nhân
- [ ] Ghi tên phiên bản, SHA-256, dung lượng, phiên bản VirtualBox vào thư mục này

## Kiểm sau khi dựng

TC-ENV-02, 03, 04 rồi TC-BOOT-01..04 trên **một** VM thử trước khi provision hàng loạt.
