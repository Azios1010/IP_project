# Prompt — implementation hạ tầng (Member A)

Sao chép khối dưới vào coding agent, mở tại thư mục gốc của repository.

```text
Role: Member A. Phase: implementation hạ tầng. Task ID tôi giao: <điền, ví dụ A06>.

Đọc docs/SHARED_CONTRACT.md, docs/MEMBER_A_TASKS.md, docs/deployment/15, docs/architecture/06 và 08.

Quyền được cấp bởi prompt này: viết source và unit test trong scripts/virtualbox/, scripts/deployment/, scripts/routing/, configs/routers/, configs/hosts/, tests/connectivity/, tests/routing/, tests/peering/. Quyền này KHÔNG bao gồm thay đổi VirtualBox: mọi lệnh tạo/sửa/boot/xóa VM phải được tôi cho phép riêng, sau khi xem output dry-run.

Quyết định phải giữ: CSV là input; interface theo contract §6; fragment/assembler theo §3; CLI và exit code theo §4; VM project nhận diện bằng prefix ipn- VÀ UUID trong .local/state; không hardcode đường dẫn (dùng .local/config).

Yêu cầu: mọi lệnh thay đổi có --dry-run; idempotent; chỉ Python standard library trừ khi tôi đồng ý thêm dependency; unit test chạy không cần VM.

Acceptance: theo dòng Acceptance của task trong MEMBER_A_TASKS. Báo rõ test nào đã chạy, test nào cần VM.

Dừng và hỏi nếu: cần đổi shared contract; cần tải/cài; guardrail disk/RAM không đạt; thao tác có thể đụng VM ngoài project.

Quy tắc:
- Đọc AGENTS.md trước. Chạy `git rev-parse --show-toplevel` và `git status --short --branch`; chỉ làm trong thư mục repo đó.
- Không tải hay cài gì; không tạo, boot, sửa, xóa VM; không đổi cấu hình VirtualBox hay mạng host; không đọc hay in credential; không commit, push, merge trừ khi tôi yêu cầu rõ.
- Không đổi topology, IP, ASN, scenario ID, test ID, CLI, schema (docs/SHARED_CONTRACT.md §7).
- Không báo PASS khi chỉ chạy mock; không báo VERIFIED khi chưa chạy thật.
```
