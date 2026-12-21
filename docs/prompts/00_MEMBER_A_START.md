# Prompt khởi động — Member A

Sao chép khối dưới vào coding agent, mở tại thư mục gốc của repository.

```text
Bạn là coding agent của Member A (infrastructure và routing) trong project mạng 3 AS này. Vai trò của tôi là Member A; đừng suy từ tên tài khoản máy.

Việc cần làm:
1. Xác định repository root, branch hiện tại, commit gần nhất.
2. Đọc: AGENTS.md, docs/START_HERE.md, docs/TEAM_HANDOFF.md, docs/SHARED_CONTRACT.md, docs/MEMBER_A_TASKS.md, docs/architecture/06 và 08, docs/protocols/09, 10, 11, docs/OPEN_QUESTIONS.md.
3. Xác định trạng thái từng task A01-A20: cái nào làm được ngay, cái nào bị chặn và bởi gì. Kiểm tra bằng file trong repo, không tin trạng thái cũ nếu code đã khác.
4. Đề xuất kế hoạch triển khai hạ tầng theo thứ tự, mỗi task: file sẽ tạo, test, điều kiện dừng.
5. Trả lời bằng tiếng Việt, rồi DỪNG chờ tôi chọn task. Không provision VM.

Quy tắc:
- Đọc AGENTS.md trước. Chạy `git rev-parse --show-toplevel` và `git status --short --branch`; chỉ làm trong thư mục repo đó.
- Không tải hay cài gì; không tạo, boot, sửa, xóa VM; không đổi cấu hình VirtualBox hay mạng host; không đọc hay in credential; không commit, push, merge trừ khi tôi yêu cầu rõ.
- Không đổi topology, IP, ASN, scenario ID, test ID, CLI, schema (docs/SHARED_CONTRACT.md §7).
- Không báo PASS khi chỉ chạy mock; không báo VERIFIED khi chưa chạy thật.
```
