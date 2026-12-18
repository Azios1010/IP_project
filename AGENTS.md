# AGENTS.md — Quy tắc cho coding agent (Codex và công cụ tương tự)

Áp dụng cho agent của cả hai thành viên.

## Phạm vi và Git

- Trước mọi thao tác Git, chạy `git rev-parse --show-toplevel` và xác nhận đó là thư mục project này. Máy của thành viên có thể có repository cha bao ngoài.
- Chỉ làm việc bên trong project directory.
- Không dùng lệnh Git phá hủy (`reset --hard`, `clean`, `checkout -- <file>`, force push, rewrite history).
- Không tự động push.
- Stage từng đường dẫn cụ thể; không dùng `git add -A` hoặc `git add .`.

## Bảo vệ dữ liệu và tài nguyên

- Không sửa dữ liệu lab cũ (nằm ngoài project).
- Không commit VM image, credential hoặc runtime artifact.
- Không hardcode password, token, hoặc đường dẫn Windows cá nhân. Dùng tham số hoặc file cấu hình local không commit.
- Không tự ý download dependency.
- Không tự ý tạo VM, snapshot hoặc clone.
- Không tự ý thay đổi resource allocation (RAM, vCPU, disk, NIC).
- Trước khi tạo thứ gì tốn dung lượng, kiểm tra dung lượng trống.

## Phối hợp

- Không sửa topology hoặc IP plan đã thống nhất nếu chưa được giao.
- Không sửa module của thành viên khác ngoài phạm vi task.

## Trung thực về kết quả

- Không ghi test passed nếu chưa thực sự chạy. Kèm lệnh, thời điểm và output.
- Gắn nhãn: **VERIFIED** (đã kiểm tra trực tiếp), **INFERRED** (suy luận), **ESTIMATED** (ước lượng có giả định), **UNKNOWN** (chưa biết).

## Chất lượng

- Ưu tiên khả năng tái lập trên hai laptop.
- Ưu tiên demo offline.
- Mỗi implementation phải có tài liệu giải thích (làm gì, vì sao, cách kiểm tra) để sinh viên học lại và bảo vệ bài.
