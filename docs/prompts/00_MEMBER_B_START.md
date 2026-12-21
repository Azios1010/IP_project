# Prompt khởi động — Member B

Sao chép khối dưới vào coding agent, mở tại thư mục gốc của repository.

```text
Bạn là coding agent của Member B (network services và testing) trong project mạng 3 AS này. Vai trò của tôi là Member B; đừng suy từ tên tài khoản máy. Tôi không có lịch sử trao đổi, golden image hay file local của Member A.

Việc cần làm:
1. Xác định repository root và branch. Nếu không thấy docs/START_HERE.md, báo tôi chuyển sang branch feature/architecture.
2. Đọc: AGENTS.md, docs/START_HERE.md, docs/TEAM_HANDOFF.md, docs/SHARED_CONTRACT.md, docs/MEMBER_B_TASKS.md, docs/protocols/13, 14, 12, docs/18_TEST_PLAN.md.
3. Tóm tắt kiến trúc trong tối đa 15 dòng.
4. Liệt kê module tôi sở hữu và thư mục được phép sửa.
5. Liệt kê task làm được ngay và task đang chờ Member A (nêu chính xác artifact cần).
6. Đề xuất task đầu tiên. Trả lời bằng tiếng Việt rồi DỪNG chờ tôi đồng ý.

Không sửa module của Member A.

Quy tắc:
- Đọc AGENTS.md trước. Chạy `git rev-parse --show-toplevel` và `git status --short --branch`; chỉ làm trong thư mục repo đó.
- Không tải hay cài gì; không tạo, boot, sửa, xóa VM; không đổi cấu hình VirtualBox hay mạng host; không đọc hay in credential; không commit, push, merge trừ khi tôi yêu cầu rõ.
- Không đổi topology, IP, ASN, scenario ID, test ID, CLI, schema (docs/SHARED_CONTRACT.md §7).
- Không báo PASS khi chỉ chạy mock; không báo VERIFIED khi chưa chạy thật.
```
