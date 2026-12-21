# Shared contract

Hai thành viên và hai coding agent tuân theo tài liệu này. Đổi nó cần cả hai review.

## 1. Network contract

Không chép lại IP plan ở đây. Đọc file chuẩn:

| Định danh | Quy ước | Chuẩn |
|---|---|---|
| Device ID | `R1`..`R9`, `PC1`..`PC4`, `TV` | [devices.csv](../topology/devices.csv) |
| ASN | 65010, 65000, 65020 | devices.csv |
| Link ID | `L01`..`L16` | [links.csv](../topology/links.csv) |
| Logical interface | `mgmt0`, `to-rN`, `lan0`, `tv0`, `data0` | [interfaces.csv](../topology/interfaces.csv) |
| IP, loopback, management | theo bảng | [05](architecture/05_IP_ADDRESSING_PLAN.md) |
| Peering policy, scenario | `SC-*` | [scenarios.csv](../topology/scenarios.csv) |
| TV source | `TV-R5`, `TV-R5-ALT`, `TV-R4`, `TV-R6` | [tv_profiles.csv](../topology/tv_profiles.csv) |
| Multicast group, RP, VPN, capacity | key/value | [services.csv](../topology/services.csv) |
| QoS flow và class | `F1`..`F4` | [qos_classes.csv](../topology/qos_classes.csv) |

## 2. Source of truth

| Dữ liệu | Chuẩn | Ghi chú |
|---|---|---|
| Device, link, NIC | CSV tương ứng | 04, 06 giải thích |
| IP baseline | 05 | `addressing.csv` là bản máy đọc, phải khớp |
| Scenario, TV profile, QoS class, service | CSV | 11-14 giải thích hành vi |
| Resource profile | [resource_profiles.csv](../topology/resource_profiles.csv) | 07 giải thích |
| Test ID, fixture | [18](18_TEST_PLAN.md) | |
| Task ID | [MEMBER_A_TASKS](MEMBER_A_TASKS.md), [MEMBER_B_TASKS](MEMBER_B_TASKS.md) | |

Đổi nguồn chuẩn thì cập nhật tài liệu phụ thuộc trong cùng PR.

## 3. Configuration contract

| Phần | Owner | Nơi đặt template |
|---|---|---|
| base, interface, netplan, RIP, OSPF, BGP, policy, static | A | `configs/routers/`, `configs/hosts/` |
| `ip pim`, `ip igmp`, RP | B | `configs/services/` |
| tc, IPsec, tunnel, traffic profile | B | `configs/services/` |
| Assembly và deploy | A | `scripts/deployment/` |

**Không ai sửa trực tiếp một `frr.conf` hoàn chỉnh.** Mỗi nguồn sinh **fragment**: danh sách khối `(context, lines)`, ví dụ `("interface to-r4", ["ip pim"])`.

Thứ tự: `10 base` → `20 interface` → `30 igp` → `40 bgp` → `50 policy` → `60 pim/igmp` → `70 vpn static`.

Assembler (A):

1. Gom khối cùng context thành **một** khối, giữ thứ tự layer (không nối file mù quáng).
2. Dòng trùng hệt: khử trùng. Cùng khóa lệnh khác giá trị (ví dụ hai `ip address`, hai cost): **lỗi**, dừng.
3. Fragment của B chỉ được thêm lệnh `ip pim`/`ip igmp` trong context interface và lệnh `ip pim` toàn cục; khác thế là lỗi.
4. Validate trước deploy (kiểm cú pháp bằng `vtysh` nếu phiên bản hỗ trợ `[PENDING]`).
5. Ghi ra `.runtime/rendered/<device>/` (ignore, không phải source of truth).
6. Deploy: backup → áp → kiểm neighbor → lỗi thì khôi phục backup.

tc, IPsec, netplan là file riêng, không trộn vào `frr.conf`; deployer áp dụng theo manifest.

## 4. CLI contract (PLANNED, chưa implement)

Exit code chung: `0` thành công; `1` kiểm tra/test FAIL; `2` sai cú pháp; `3` thiếu precondition (BLOCKED); `4` lỗi thực thi (ERROR); `5` bị safety guard từ chối; `6` INCONCLUSIVE.

| Command | Owner | Purpose | Input → Output | Precondition | Side effect | Khi lỗi | Dry-run | Phụ thuộc |
|---|---|---|---|---|---|---|---|---|
| `ipnet doctor` | A | kiểm host | local config → report | — | không | liệt kê hết | không cần | — |
| `ipnet validate` | A | kiểm CSV, render | repo → lỗi | — | ghi `.runtime/` | liệt kê hết | không cần | loader |
| `ipnet provision` | A | tạo clone, NIC, MAC | CSV, profile → VM | golden-local, guardrail | VM project | rollback VM vừa tạo | có | validate |
| `ipnet start` | A | boot theo thứ tự | profile → trạng thái | provisioned | VM chạy | dừng đợt, báo | có | provision |
| `ipnet bootstrap` | A | identity, mgmt IP | device → SSH-ready | start | guest, cable | giữ console | có | 08 |
| `ipnet deploy` | A | áp config | fragment → guest | bootstrap | guest | khôi phục backup | có | assembler |
| `ipnet status` | A | trạng thái | device → bảng | — | không | báo phần thiếu | không cần | executor |
| `ipnet scenario` | A (peering), B (MC, VPN, QoS) | chuyển scenario | SC-id → state | deploy | guest, cable, NIC TV | về scenario trước | có | deploy |
| `ipnet test` | B | chạy test | TC/TS-id → result | theo fixture | traffic | ERROR + teardown | có (in kế hoạch) | scenario, executor |
| `ipnet collect` | B | sanitize, tóm tắt | run-id → `results/` | có run | file | không ghi bản sanitized dở | có | runner |
| `ipnet stop` | A | shutdown ACPI | profile → poweroff | — | VM tắt | báo VM không tắt, không force | có | — |

## 5. Test framework contract

- Test ID: `TC-<NHÓM>-NN`. Suite: `TS-<NHÓM>`. Fixture: `FX-<TÊN>`. Scenario: `SC-*`.
- Run ID: `YYYYMMDDTHHMMSSZ-<A|B>-<4 hex>`; không chứa tên máy hay tên người.
- Chọn thiết bị bằng device ID; không dùng IP hay tên VM trực tiếp trong test.
- Assertion: `{name, observed, operator, expected}`; operator: `eq`, `ne`, `ge`, `le`, `contains`, `absent`.
- Trạng thái: `PASS`, `FAIL`, `ERROR`, `SKIPPED`, `BLOCKED`, `NOT_RUN`, `INCONCLUSIVE`.
- Cleanup: theo fixture ở [18](18_TEST_PLAN.md).
- `mode`: `mock` hoặc `live`. Kết quả `mock` chỉ chứng minh logic code.
- Framework chỉ dùng Python standard library (`unittest`), Python ≥ 3.9 `[ASSUMPTION]`, để không phải tải gì.

Ví dụ **schema** (dữ liệu minh họa, không phải kết quả):

```json
{
  "schema_version": 1,
  "run_id": "20000101T000000Z-B-0000",
  "test_id": "TC-QOS-04",
  "scenario_id": "SC-Q1-ON",
  "mode": "mock",
  "status": "NOT_RUN",
  "started": null,
  "duration_s": null,
  "assertions": [{"name": "f1_goodput_mbit", "observed": null, "operator": "ge", "expected": 5.7}],
  "evidence": [{"file": "tc_class.txt", "sha256": null}],
  "reason": ""
}
```

### Đường dẫn evidence

| Tầng | Đường dẫn | Git |
|---|---|---|
| Raw | `results/raw/<run-id>/<test-id>/` (output, log, pcap, `result.json`) | không |
| Sanitized | `results/sanitized/<run-id>/manifest.json`, `<test-id>.json`, `<test-id>.md` | có, sau khi người đọc lại |
| Summary | `results/summary/<suite-id>-<run-id>.md` hoặc `.csv` | có |

`manifest.json`: run id, commit hash, golden version, danh sách test, trạng thái, hash file. Sanitize **theo allowlist trường**, không chỉ lọc từ cấm: bỏ MAC, hostname máy thật, tên người dùng, đường dẫn local, key, mật khẩu.

## 6. Inter-module contract

```text
Inventory.load(repo_root) -> Inventory{devices, links, interfaces, scenarios, tv_profiles, qos_classes, services}
ConnectionProvider.session(device_id) -> Session            # owner A
Executor.run(device_id, argv: list, timeout_s, sudo=False)
    -> CommandResult{exit_code, stdout, stderr, duration_s, timed_out}   # owner A
Renderer.fragments(inventory, device_id) -> [Fragment]      # A và B, mỗi bên phần mình
Assembler.build(device_id, fragments) -> files              # A
Deployer.apply(device_id, files, dry_run) -> Change         # A
ScenarioController.apply(scenario_id, dry_run) -> State     # A/B
TestRunner.run(ids, executor, mode) -> [TestResult]         # B
EvidenceCollector.store(result); .sanitize(run_id)          # B
```

B viết `FakeExecutor` (trả output mẫu từ fixture) cùng interface `Executor`; **không** viết lại SSH executor. Loader thuộc A; trước khi A giao, B dùng đối tượng inventory giả trong test. Mock PASS ≠ integration PASS.

## 7. Change management

| Thay đổi | Ai quyết |
|---|---|
| Code, template trong thư mục của mình; thêm fixture/test nội bộ | owner |
| Topology, IP, ASN, link, scenario ID, test ID đã công bố, CLI, schema, fragment rule, file này | cả hai review |
| VPN công nghệ, mức băng thông, công cụ đo, phạm vi nguồn multicast | giảng viên |
| Tải/cài gói; tạo, sửa, xóa VM; đổi cấu hình VirtualBox/host; commit, push, merge | người dùng của laptop đó cho phép |

Cần đổi file của owner khác: mở PR riêng nhỏ hoặc ghi yêu cầu vào PR/issue; không sửa kèm.

Ownership đầy đủ: [AGENTS.md](../AGENTS.md).
