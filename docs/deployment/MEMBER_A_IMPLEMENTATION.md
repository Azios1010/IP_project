# Phần Member A: code, cách chạy, trạng thái

**Trạng thái chung: IMPLEMENTED, chưa VERIFIED.** Mới chạy unit test và dry-run trên máy Windows; chưa boot VM nào, chưa cấu hình nào được FRR/netplan/nftables thật kiểm tra.

## Bản đồ

| Task | File | Làm gì, vì sao | Cách kiểm tra |
|---|---|---|---|
| A06 | `scripts/deployment/inventory.py` | CSV là nguồn duy nhất, không chép IP vào code | unit test |
| A07 | `scripts/deployment/validate.py` | bắt lỗi topology trước khi đụng VM | unit test, `validate` |
| A10 | `scripts/deployment/executor.py` | dùng `ssh` của hệ thống: không phải tải gì | unit test với ssh giả; guest thật: chưa |
| A11 | `scripts/deployment/assembler.py`, `fragments.py` | gộp fragment của A và B, xung đột thì dừng | unit test |
| A12 | `scripts/deployment/render.py`, `deployer.py` | netplan, sysctl, firewall; so sánh, backup, khôi phục | unit test với guest giả |
| A13–A15 | `scripts/routing/frr.py`, `configs/routers/routing_policy.json` | RIP, OSPF, BGP, static, route-map | unit test; TC-RIP/OSPF/BGP chưa |
| A05, A08 | `scripts/virtualbox/` | linked clone, MAC cố định, chỉ sửa VM do project tạo | unit test, dry-run |
| A09 | `scripts/deployment/bootstrap.py` | DHCP tạm → IP tĩnh → firewall → cắm cable data | chỉ dry-run |
| A16–A18 | `scripts/routing/scenario.py`, `tests/*/checks.py` | đổi scenario, kiểm tra end-to-end, failover | parser có unit test; live: chưa |
| A04 | [GOLDEN_IMAGE](GOLDEN_IMAGE.md) | đặc tả golden | — |

## Cách chạy (từ thư mục gốc repo)

```powershell
python -m unittest discover -s tests/connectivity
python -m unittest discover -s tests/routing
python -m unittest discover -s tests/peering

python -m scripts.deployment.cli validate
python -m scripts.deployment.cli render            # ghi .runtime/rendered/<thiết bị>/
python -m scripts.deployment.cli provision --profile igp --dry-run
python -m scripts.deployment.cli scenario SC-P2 --dry-run
```

Khi có lab: chép `configs/hosts/config.example.json` thành `.local/config.json`, rồi `doctor → provision → bootstrap → deploy → status`; kiểm tra bằng `python -m tests.connectivity.checks` (đặt SC-P0 trước để đúng TC-E2E-01), `python -m tests.routing.checks`, `python -m tests.peering.checks`.

## Giao cho Member B

- `load_inventory() -> Inventory`
- `Executor.run(device_id, argv, timeout, input_text) -> CommandResult`
- `Fragment(device, layer, owner, blocks)`; dạng JSON ở đầu `fragments.py`, nạp bằng `--fragments <thư mục>`. Owner B chỉ được thêm `ip pim`/`ip igmp`.
- `ScenarioController.apply(scenario_id, dry_run)`: chỉ nhóm peering; MC, QoS, VPN là phần của B.

## Giả định phải kiểm trên guest

| Giả định | Nơi dùng |
|---|---|
| FRR có trong guest và nhận cú pháp đã sinh (đặc biệt `vtysh -C -f`, `passive-interface`) | A13–A15, deploy |
| netplan `set-name` theo MAC, `link-local: []` | render |
| nftables có sẵn | firewall mgmt0 |
| virtio-net và NIC thứ 5 hoạt động | provision R2, R7 |
| `VBoxManage dhcpserver findlease` trả dòng `IP Address:` | bootstrap |
| `controlvm setlinkstate` giữ sau reboot (`start` vẫn cắm lại cho chắc) | cable |
| Khóa JSON của `show ... json` đúng như parser đọc | checks |

## Chưa làm được nếu không có VM hoặc phần của B

A01 (guest audit), A02 (chọn base VM), phần chạy thật của A05, A08, A09, A12–A18, A19 (cần B10, B14), A20 (tổng duyệt offline).
