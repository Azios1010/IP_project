# Prompt — test framework (Member B)

Sao chép khối dưới vào coding agent, mở tại thư mục gốc của repository.

```text
Role: Member B. Tasks: B04-B07 (schema kết quả, test runner, mock executor, evidence collector).

Đọc docs/SHARED_CONTRACT.md §5-6, docs/18_TEST_PLAN.md, docs/MEMBER_B_TASKS.md.

Quyền được cấp: viết source và unit test trong tests/framework/ (và mẫu dữ liệu trong đó). Không cần FRR, VirtualBox hay guest.

Làm theo thứ tự:
1. Model kết quả test theo schema §5, có validator; trạng thái PASS, FAIL, ERROR, SKIPPED, BLOCKED, NOT_RUN, INCONCLUSIVE; trường mode mock/live.
2. Executor interface đúng §6 và FakeExecutor trả output từ fixture, ghi lại lệnh đã gọi.
3. Runner: nạp test, fixture có setup/teardown, dependency (chưa PASS thì BLOCKED), teardown chạy cả khi lỗi.
4. Evidence: ghi results/raw/<run-id>/<test-id>/; sanitize theo allowlist trường sang results/sanitized/; tạo manifest.
5. Parser tests và static validation CSV (dùng inventory giả nếu loader của Member A chưa có; không viết lại SSH executor).

Chỉ Python standard library, chạy bằng python -m unittest. Test sanitizer phải dùng secret/MAC giả để chứng minh bị loại.

Không được ghi kết quả mock như kết quả mạng thật: không tạo file nào trong results/sanitized/ hay results/summary/ từ run mode=mock để commit.

Kết thúc: liệt kê file, lệnh test và output thật, phần còn phụ thuộc Member A.

Quy tắc:
- Đọc AGENTS.md trước. Chạy `git rev-parse --show-toplevel` và `git status --short --branch`; chỉ làm trong thư mục repo đó.
- Không tải hay cài gì; không tạo, boot, sửa, xóa VM; không đổi cấu hình VirtualBox hay mạng host; không đọc hay in credential; không commit, push, merge trừ khi tôi yêu cầu rõ.
- Không đổi topology, IP, ASN, scenario ID, test ID, CLI, schema (docs/SHARED_CONTRACT.md §7).
- Không báo PASS khi chỉ chạy mock; không báo VERIFIED khi chưa chạy thật.
```
