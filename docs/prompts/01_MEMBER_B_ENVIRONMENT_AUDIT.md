# Prompt — audit laptop thứ hai (Member B)

Sao chép khối dưới vào coding agent, mở tại thư mục gốc của repository.

```text
Role: Member B. Task: B02, audit read-only laptop của tôi.

Đọc docs/architecture/07_RESOURCE_BUDGET.md và docs/deployment/16_REPRODUCIBILITY.md.

Kiểm tra: phiên bản host OS; CPU; RAM vật lý và đang trống; dung lượng từng ổ; VirtualBox và VBoxManage (phiên bản); hardware virtualization và VBS/Hyper-V; Git; SSH client; Python (phiên bản, standard library); VM lab đang đăng ký (chỉ tên và trạng thái); host-only adapter và DHCP server (chỉ đọc); khả năng chạy 14 VM x 512 MiB theo công thức ở tài liệu 07.

Giới hạn: chỉ lệnh đọc; không tải, không cài, không boot VM, không đổi cấu hình; không quét toàn ổ đĩa; không mở file cá nhân hay credential.

Kết quả:
1. Báo cáo chi tiết lưu ở environment_audit/ (đã ignore; kiểm tra bằng git check-ignore), không commit.
2. Một bản tóm tắt ngắn không có tên người, tên máy, đường dẫn cá nhân, để tôi gửi Member A: RAM, CPU, disk trống, phiên bản VirtualBox/Python/Git, VBS, kết luận đủ/thiếu cho profile nào.
Nhãn VERIFIED / INFERRED / UNKNOWN cho từng mục.

Quy tắc:
- Đọc AGENTS.md trước. Chạy `git rev-parse --show-toplevel` và `git status --short --branch`; chỉ làm trong thư mục repo đó.
- Không tải hay cài gì; không tạo, boot, sửa, xóa VM; không đổi cấu hình VirtualBox hay mạng host; không đọc hay in credential; không commit, push, merge trừ khi tôi yêu cầu rõ.
- Không đổi topology, IP, ASN, scenario ID, test ID, CLI, schema (docs/SHARED_CONTRACT.md §7).
- Không báo PASS khi chỉ chạy mock; không báo VERIFIED khi chưa chạy thật.
```
