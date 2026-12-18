# AGENTS.md — Quy tắc cho coding agent

Áp dụng cho agent của cả hai thành viên.

## Trước khi bắt đầu task

Xác định và nêu ra: repository root (`git rev-parse --show-toplevel`), branch, **vai trò được người dùng giao** (Member A hay B; không suy từ tên tài khoản máy), task ID, tài liệu liên quan, phạm vi quyền được cấp. Người mới: [docs/START_HERE.md](docs/START_HERE.md).

## Phạm vi quyền

Mỗi loại việc cần quyền riêng; quyền cho loại này không kéo theo loại khác:

| Loại | Ghi chú |
|---|---|
| Sửa tài liệu | theo task |
| Viết source, unit test tĩnh | theo task, trong thư mục sở hữu |
| Chạy lệnh trong guest | người dùng cho phép |
| Tạo/sửa/boot/xóa VM, đổi VirtualBox hay mạng host | người dùng cho phép rõ, sau dry-run |
| Tải/cài gói | người dùng cho phép |
| Commit, push, merge, đăng ra ngoài | người dùng yêu cầu rõ |

Không tự chuyển sang phase mới.

## Git

- Kiểm tra Git root trước mọi thao tác; máy có thể có repository cha.
- Không `reset --hard`, `clean`, `checkout -- <file>`, force push, rewrite history.
- Stage từng đường dẫn; không `git add -A` hay `git add .`.

## Dữ liệu và tài nguyên

- Không sửa lab cũ nằm ngoài project.
- Không commit VM image, credential, key, MAC inventory, pcap, log thô.
- Không hardcode password, token, đường dẫn cá nhân; dùng `.local/`.
- Kiểm tra dung lượng trống trước khi tạo thứ tốn dung lượng.

## Ownership

| Owner | Đường dẫn |
|---|---|
| A | `scripts/virtualbox/`, `scripts/deployment/`, `scripts/routing/`, `configs/routers/`, `configs/hosts/`, `tests/connectivity/`, `tests/routing/`, `tests/peering/` |
| B | `scripts/multicast/`, `scripts/qos/`, `scripts/vpn/`, `configs/services/`, `tests/framework/`, `tests/multicast/`, `tests/qos/`, `tests/vpn/`, schema trong `results/` |
| Chung (cả hai review) | `topology/`, `docs/architecture/`, `docs/requirements/`, `docs/SHARED_CONTRACT.md`, `docs/18_TEST_PLAN.md`, `README.md`, `AGENTS.md`, `CONTRIBUTING.md`, `.gitignore`, `.gitattributes` |
| Người viết phần đó | `docs/protocols/`, `docs/deployment/`, `report/`, `docs/defense/`, `results/sanitized/`, `results/summary/` |

Cần đổi file của owner khác: đề xuất bằng PR riêng hoặc yêu cầu trong PR; không sửa kèm, không ghi đè việc của người khác.

## Hành vi

- Không sửa kiến trúc ngoài phạm vi task; không tạo topology mới; không đổi IP, ASN, scenario ID khi chưa được giao và review ([contract §7](docs/SHARED_CONTRACT.md)).
- Không báo PASS khi chỉ mock; không báo runtime VERIFIED khi chưa chạy thật.

## Trung thực về kết quả

Test passed chỉ khi đã chạy, kèm lệnh, thời điểm, output. Gắn nhãn **VERIFIED**, **INFERRED**, **ESTIMATED**, **UNKNOWN**.

## Chất lượng

Ưu tiên tái lập trên hai laptop và demo offline. Mỗi implementation có giải thích (làm gì, vì sao, cách kiểm tra) để sinh viên bảo vệ bài.
