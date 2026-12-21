# 16 — Reproducibility

Mục tiêu: laptop thứ hai dựng lại được. **`git clone` chưa đủ**: thiếu base image thì không tạo được VM.

## Trong và ngoài Git

| Trong Git | Ngoài Git |
|---|---|
| docs, topology CSV, templates config, scripts, test spec, checksum + phiên bản golden, `config.example` | golden image, VM, snapshot, key, password, VPN key, `.local/`, kết quả thô |

## Phân phối base `[DESIGN DECISION]`

1. Người dựng xuất golden **đã khử thông tin** thành OVA.
2. Ghi `golden-vX`, SHA-256, kích thước, phiên bản VirtualBox vào `docs/deployment/`.
3. Chuyển bằng ổ USB NTFS/exFAT (FAT32 giới hạn 4 GiB/file). Không yêu cầu cloud.
4. Máy nhận: kiểm tra checksum → import → **cá nhân hóa local** (console: thêm public key của mình, niêm phong lại identity, xem [08](../architecture/08_MANAGEMENT_NETWORK.md)) → snapshot `golden-local` → linked clone **tại chỗ**.

OVA chia sẻ không chứa public key hay private key của ai.

Không gửi differencing VDI: nó vô dụng nếu thiếu parent đúng UUID. Kích thước OVA: chưa biết.

## Khử thông tin trước khi chia sẻ

Lịch sử shell, SSH key và `authorized_keys`, host key, machine-id, log, cache apt, netplan cũ, tài khoản/mật khẩu cá nhân (tạo tài khoản lab mới). Golden không được tạo từ ổ đĩa còn dữ liệu cá nhân mà chưa rà soát.

## Khác biệt máy

| Mục | Xử lý |
|---|---|
| Phiên bản VirtualBox | cùng major.minor (7.2.x); `doctor` cảnh báo nếu khác |
| Đường dẫn | chỉ trong `.local/config`; không hardcode |
| RAM/disk yếu hơn | resource profile (`full`, `bgp`, `multicast`) |
| Host-only subnet xung đột | đổi prefix trong local config, render lại |
| Không có VBS | hiệu năng khác; kết quả QoS phải đo lại trên máy đó |
| SSH key | mỗi người tự sinh; nạp public key ở bước cá nhân hóa golden |
| Mật khẩu console của account lab | trao đổi ngoài Git |

## Quy trình

`clone repo → điền .local/config → doctor → validate → import golden → cá nhân hóa → provision → start → bootstrap → deploy → test core → stop`.

## Validation sau triển khai

TC-REP-01: core test (TOP, E2E, POL, MC-01) PASS trên máy 2. Ghi phiên bản FRR/kernel của cả hai máy; phải giống vì cùng golden.

## Failure modes

Checksum sai (copy lỗi); UUID trùng khi import lần hai (không import đè, đổi tên); MAC trùng với VM sẵn có; thiếu disk giữa chừng.
