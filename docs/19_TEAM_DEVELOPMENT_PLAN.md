# 19 — Team development plan

## Phân công

| Member A | Member B |
|---|---|
| VirtualBox automation, provisioning, golden | VPN, multicast |
| Management network | QoS, traffic generation, đo hiệu năng |
| IP addressing, IGP, BGP, peering | **Test runner, evidence collector, resource monitor** |
| Routing integration tests | Tái tạo trên máy 2, test MC/QoS |

**Cân bằng:** nếu chia theo giao thức thuần thì A dồn việc ở đầu còn B phải chờ. Vì vậy test framework và resource monitor chuyển sang B (làm song song khi chưa có mạng), và B thử trước pimd/tc trên topology nhỏ (2 router + 2 host) ngay khi có golden. Việc chung: review kiến trúc, integration, tài liệu, demo, **mỗi người phải giải thích được phần của người kia**.

## Ownership

| Đường dẫn | Owner |
|---|---|
| `scripts/virtualbox/`, `scripts/deployment/`, `scripts/routing/`, `configs/routers/` (IGP/BGP), `tests/connectivity/`, `tests/routing/`, `tests/peering/` | A |
| `scripts/multicast/`, `scripts/vpn/`, `scripts/qos/`, `configs/services/`, template PIM/VPN/tc, `tests/multicast/`, `tests/qos/`, `results/` schema | B |
| `topology/*.csv`, `docs/architecture/05`, `06`, `docs/DECISION_LOG.md`, root README/AGENTS | **Chung: PR cần cả hai** |
| `report/`, `docs/defense/` | theo mục, review chéo |

## Shared interfaces (chốt trước khi song song)

| Interface | Định nghĩa |
|---|---|
| Device names, Link ID, scenario ID | `topology/*.csv` |
| Interface ID | `mgmt0`, `to-rN`, `lan0`, `tv0`, `data0` |
| IP, ASN | 05, devices.csv |
| Management access | SSH key, IP ở 05, user lab (từ local config) |
| Config format | template + biến từ CSV; output theo VM trong `.local/rendered/<device>/` |
| Test ID | 18 |
| Evidence format | `results/<run-id>/<TC-id>/result.json` gồm `tc, scenario, started, status, commands, metrics`; output thô ở `results/raw/` (ignore) |
| Module boundary | FRR config chia file theo phần (base, igp, bgp do A; pim do B); deployer của A ghép |

**File phải thống nhất trước:** 5 CSV, 05, 06, schema evidence, quy ước template FRR.

## Branch và PR

`main`, `feature/virtualbox`, `routing`, `peering`, `vpn`, `multicast`, `qos`, `testing`, `report`. Chưa tạo branch nào. PR nhỏ, người kia review, ghi test đã chạy (hoặc "chưa chạy"); không force push.

## Integration checkpoints

| CP | Khi | Điều kiện |
|---|---|---|
| CP0 | sau Phase 1 | cả hai đọc và duyệt CSV/05/06 |
| CP1 | golden xong | cả hai import được, TC-ENV-02/03 PASS |
| CP2 | baseline routing | TC-E2E-01 PASS, B bắt đầu trên topology thật |
| CP3 | multicast | TC-MC + regression routing |
| CP4 | QoS | TC-QOS + regression MC |
| CP5 | demo | TC-OFF-01 trên cả hai máy |

## Hai coding agent trên hai laptop

- Mỗi agent đọc `AGENTS.md`, 19, CSV trước khi làm; chỉ sửa thư mục của mình trong task.
- Đổi interface chung: **đề xuất bằng PR riêng**, không sửa kèm trong feature.
- Không đoán trạng thái máy bên kia; mọi giả định ghi vào OPEN_QUESTIONS.
- Kết quả phải kèm evidence; "code chạy được" không bằng "test PASS".
- Kiểm tra Git root trước thao tác Git (máy có thể có repo cha); không push khi chưa được yêu cầu.
