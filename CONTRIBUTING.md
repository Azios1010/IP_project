# Cộng tác (2 người)

## Branch

| Branch | Mục đích |
|---|---|
| `main` | bản đã tích hợp |
| `feature/architecture` | thiết kế (branch hiện tại của Phase 1.2) |
| `feature/virtualbox`, `feature/bootstrap` | VM, NIC, identity, management |
| `feature/routing`, `feature/peering` | IP, RIP, OSPF, BGP, policy |
| `feature/testing` | test framework, evidence |
| `feature/multicast`, `feature/qos`, `feature/vpn` | dịch vụ |
| `feature/report` | báo cáo |

Repository GitHub đã có (`origin`). Branch công việc được tạo khi bắt đầu task.

## Bắt đầu

```bash
git clone https://github.com/Azios1010/IP_project.git
cd IP_project
git rev-parse --show-toplevel          # phải là thư mục vừa clone
git config --local user.name  "<tên hiển thị>"
git config --local user.email "<địa chỉ noreply của GitHub>"
git switch feature/architecture        # cho tới khi thiết kế được merge vào main
```

## Làm một task

Sau khi thiết kế đã vào `main`:

```bash
git switch main
git pull --ff-only
git switch -c feature/routing          # Member A; Member B ví dụ: feature/testing
git status --short
git add scripts/routing/<file> tests/routing/<file>
git diff --cached
git commit -m "feat(routing): render OSPF fragments (A14)"
git push -u origin feature/routing
```

Commit: `<type>(<scope>): <mô tả> (<task ID>)`, type là `feat`, `fix`, `docs`, `test`, `chore`.

**Đổi shared contract** (topology, IP, CLI, schema, scenario): branch riêng, ví dụ `docs/contract-<chủ đề>`, chỉ chứa thay đổi đó, cả hai duyệt trước khi code phụ thuộc. **Đổi tài liệu** thuần: `docs: ...`, không trộn với code.

## Đồng bộ và conflict

```bash
git fetch origin
git merge origin/main      # không rebase branch đã chia sẻ
```

Conflict: mở file, hiểu cả hai phía, hỏi owner nếu là file của họ, chạy lại test, `git add <file>`, `git commit`. Muốn hủy merge đang dở: `git merge --abort`.

## Pull Request

Mô tả: task ID; thay đổi gì và vì sao; test đã chạy (lệnh + output) hoặc "chưa chạy"; ảnh hưởng tới người kia. Người còn lại review ([prompt](docs/prompts/REVIEW_PULL_REQUEST.md)) trước khi merge.

## Test evidence

Raw ở `results/raw/` (local). Chỉ commit bản sanitized/summary đã đọc lại ([contract §5](docs/SHARED_CONTRACT.md)). Mock ghi rõ là mock.

## Definition of Done

- Đạt acceptance của task; test liên quan đã chạy, test cần VM ghi rõ trạng thái.
- Tài liệu giải thích cập nhật; contract còn khớp.
- `git diff` không có secret, artifact, đường dẫn cá nhân.
- Người kia đã review.

## Không làm

Force push, rewrite lịch sử đã chia sẻ, commit thẳng `main`, đưa VM image/credential lên GitHub (chia sẻ riêng, ghi checksum).
