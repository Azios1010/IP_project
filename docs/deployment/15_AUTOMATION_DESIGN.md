# 15 — Automation design

**Mọi lệnh dưới đây là PLANNED, chưa tồn tại.** Ngôn ngữ: Python 3 gọi `VBoxManage` và SSH; PowerShell chỉ làm wrapper. SSH: OpenSSH có sẵn hoặc Paramiko `[PENDING: cách đóng gói dependency offline]`.

## Command interface

| Lệnh (PLANNED) | Việc | Thay đổi gì |
|---|---|---|
| `ipnet doctor` | kiểm tra host, VBox, disk, RAM, adapter | không |
| `ipnet validate` | kiểm tra CSV và config render | không |
| `ipnet provision` | tạo clone, NIC, MAC | VM của project |
| `ipnet start [--profile]` | headless theo thứ tự | trạng thái VM |
| `ipnet bootstrap` | identity, management IP cuối cùng ([08](../architecture/08_MANAGEMENT_NETWORK.md)) | guest, cable |
| `ipnet deploy` | đẩy config | guest |
| `ipnet status` | VM, SSH, neighbor | không |
| `ipnet scenario <SC-id>` | chuyển scenario | guest, cable |
| `ipnet test <TC-id\|group>` | chạy test | traffic |
| `ipnet collect` | gom evidence | `results/` |
| `ipnet stop` | ACPI shutdown | trạng thái VM |

Contract đầy đủ (input, exit code, side effect, owner): [SHARED_CONTRACT](../SHARED_CONTRACT.md).

Mọi lệnh thay đổi có `--dry-run` (in lệnh VBoxManage/SSH sẽ chạy) và log.

## Module

| Module | Responsibility | Input → Output | Phụ thuộc | Lỗi xử lý | Idempotency | Validation | Owner |
|---|---|---|---|---|---|---|---|
| env-checker | host đủ điều kiện | local config → report | VBoxManage | thiếu thì dừng | chỉ đọc | TC-ENV-01..03 | A |
| inventory-loader | nạp CSV | CSV → model | — | schema lỗi thì dừng | thuần | unit check | A |
| topology-validator | tính đúng | model → lỗi | loader | liệt kê hết lỗi | thuần | TC-TOP-01 | A |
| vm-provisioner | clone từ golden | model → VM | golden, checker | rollback **chỉ** VM vừa tạo trong lần chạy | có rồi thì skip | ownership check | A |
| nic-configurator | slot, intnet, MAC | interfaces.csv → VM settings | VM tắt | VM đang chạy thì từ chối | so trước khi ghi | TC-TOP-02 | A |
| guest-bootstrapper | identity, mgmt IP | VM mới → SSH-ready | mgmt | timeout, giữ console | marker trong guest | TC-MGMT-01 | A |
| ssh-manager | phiên SSH | host, key → result | OpenSSH/Paramiko | retry có giới hạn | — | known_hosts riêng | A |
| config-renderer | template → file | CSV + template + fragment → `.runtime/rendered` | loader | biến thiếu thì lỗi | deterministic | diff | A (khung), B (PIM, VPN, tc) |
| config-deployer | áp dụng | file → guest | ssh | backup, khôi phục khi verify fail | so hash | status sau deploy | A |
| scenario-controller | P0..Q2 | scenarios.csv → state | deployer | về SC-P1 | khai báo trạng thái đích | đọc lại state | A (peering), B (MC, QoS) |
| test-runner | chạy TC | test spec → kết quả | ssh, scenario | FAIL khác ERROR | reset sau test | — | B |
| evidence-collector | lưu output | kết quả → `results/raw/`, `sanitized/`, `summary/` | runner | giới hạn kích thước | run-id mới | manifest + hash | B |
| resource-monitor | RAM/disk/CPU | — → cảnh báo | host | dừng theo guardrail | chỉ đọc | TC-RES | B |

## An toàn (bắt buộc)

1. **Ownership:** VM project có prefix `ipn-` và UUID ghi trong `.local/state`; lệnh sửa/xóa chỉ chạy khi **cả hai** khớp.
2. Không bao giờ `unregistervm --delete` VM ngoài danh sách; không có lệnh "xóa tất cả".
3. Không sửa thư mục lab cũ; golden tạo bằng full clone, VM nguồn chỉ được đọc.
4. Không password trong Git; key ở thư mục người dùng.
5. Không download; không apt trong luồng tự động.
6. Không đổi cấu hình global của Windows/VirtualBox; nếu cần (adapter host-only) thì dừng và hỏi.
7. Kiểm tra guardrail ([07](../architecture/07_RESOURCE_BUDGET.md)) trước provision/start.

## Cấu hình local

`.local/config` (đã ignore): đường dẫn VBoxManage, thư mục chứa clone, tên adapter host-only, đường dẫn key, profile. Repo chỉ chứa `config.example`.

## Verification và failure modes

VBoxManage không trong PATH (tìm qua biến cài đặt); VM bị khóa bởi GUI; SSH chưa sẵn sàng (chờ banner, có timeout). Kiểm chứng: chạy `provision` hai lần, lần hai không đổi gì (TC-REP-02).
