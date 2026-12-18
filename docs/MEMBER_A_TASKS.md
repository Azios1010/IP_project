# Member A tasks

Role: infrastructure, provisioning và routing lead. Đọc trước: [START_HERE](START_HERE.md), [SHARED_CONTRACT](SHARED_CONTRACT.md).

Quy ước: **Offline** = làm ngay không cần VM; **VM** = cần người dùng cho phép tạo/đổi VM; **Partial** = viết và test một phần được; **Integrated** = cần backbone chạy. Effort là giờ người (ước lượng, độ tin cậy thấp), không gồm thời gian agent chạy. Được sửa: chỉ thư mục ghi ở task; ngoài ra theo [SHARED_CONTRACT](SHARED_CONTRACT.md) §7. Mọi task hiện **chưa implement**.

## Giai đoạn chuẩn bị

### A01 — Hoàn tất guest capability audit

`P0` · VM · **BLOCKED (chờ cho phép boot)** · 2-4 h

- Đọc: [07](architecture/07_RESOURCE_BUDGET.md), [OPEN_QUESTIONS](OPEN_QUESTIONS.md)
- Input → Output: VM lab sẵn có (chỉ đọc) → báo cáo local và bản tóm tắt sạch
- Thư mục: environment_audit/ (local)
- Dependency: người dùng cho phép, host offline
- Acceptance / test: TC-ENV-02, TC-ENV-03
- Handoff: gửi B: phiên bản guest, FRR, iperf, kernel

### A02 — Chọn base VM

`P0` · Offline · **BLOCKED (A01)** · 1-2 h

- Đọc: báo cáo A01
- Input → Output: kết quả audit → quyết định trong DECISION_LOG
- Thư mục: docs/
- Dependency: A01
- Acceptance / test: tiêu chí ghi rõ, không sửa VM nguồn
- Handoff: cả hai duyệt

### A03 — Chốt chỗ đặt golden và clone

`P0` · Offline · **READY FOR DEVELOPMENT** · 0.5-1 h

- Đọc: [07](architecture/07_RESOURCE_BUDGET.md)
- Input → Output: dung lượng trống → quyết định
- Thư mục: docs/
- Dependency: người dùng
- Acceptance / test: còn ≥ guardrail
- Handoff: cập nhật OQ-03

### A04 — Đặc tả golden image

`P0` · Offline · **READY FOR DEVELOPMENT** · 2-3 h

- Đọc: [08](architecture/08_MANAGEMENT_NETWORK.md), [16](deployment/16_REPRODUCIBILITY.md)
- Input → Output: stage 0 và 0b → checklist golden, profile bootstrap
- Thư mục: docs/deployment/, configs/hosts/
- Dependency: A01 để chốt gói
- Acceptance / test: đủ mục sanitize, không key
- Handoff: B review danh sách gói (pimd, iperf, sch_htb)

### A05 — Kiểm 5 NIC và bootstrap trên một VM

`P0` · VM · **BLOCKED (golden thử)** · 3-6 h

- Đọc: [06](architecture/06_INTERFACE_MAPPING.md), [08](architecture/08_MANAGEMENT_NETWORK.md)
- Input → Output: VM thử → kết quả
- Thư mục: scripts/virtualbox/
- Dependency: A04, cho phép VM
- Acceptance / test: TC-ENV-04, TC-BOOT-01..04
- Handoff: công bố phương án NIC

## Automation nền

### A06 — Topology loader

`P0` · Offline · **READY FOR DEVELOPMENT** · 2-4 h

- Đọc: [SHARED_CONTRACT](SHARED_CONTRACT.md) §6
- Input → Output: CSV → object Inventory
- Thư mục: scripts/deployment/
- Dependency: —
- Acceptance / test: unit test nạp đủ CSV
- Handoff: giao B interface Inventory

### A07 — Topology validator

`P0` · Offline · **READY FOR DEVELOPMENT** · 2-4 h

- Đọc: [18](18_TEST_PLAN.md)
- Input → Output: Inventory → danh sách lỗi
- Thư mục: scripts/deployment/
- Dependency: A06
- Acceptance / test: TC-TOP-01; bắt được CSV cố tình sai
- Handoff: B dùng trong framework

### A08 — VM provisioning và nic-configurator

`P1` · VM · **BLOCKED (golden)** · 6-10 h

- Đọc: [15](deployment/15_AUTOMATION_DESIGN.md), [06](architecture/06_INTERFACE_MAPPING.md)
- Input → Output: Inventory → VM
- Thư mục: scripts/virtualbox/
- Dependency: A05, A06
- Acceptance / test: TC-TOP-02, TC-REP-02; dry-run; ownership guard
- Handoff: script chạy được trên máy B

### A09 — Management bootstrap

`P1` · VM · **BLOCKED (A05)** · 4-8 h

- Đọc: [08](architecture/08_MANAGEMENT_NETWORK.md)
- Input → Output: clone → SSH IP tĩnh
- Thư mục: scripts/deployment/
- Dependency: A08
- Acceptance / test: TC-MGMT-01
- Handoff: hướng dẫn cho máy B

### A10 — SSH executor

`P0` · Partial · **READY FOR DEVELOPMENT** · 3-5 h

- Đọc: [SHARED_CONTRACT](SHARED_CONTRACT.md) §6
- Input → Output: device, argv → CommandResult
- Thư mục: scripts/deployment/
- Dependency: A06, test thật cần guest
- Acceptance / test: unit test với server giả, có timeout
- Handoff: giao B interface Executor sớm

### A11 — Config assembler

`P0` · Partial · **READY FOR DEVELOPMENT** · 4-6 h

- Đọc: [SHARED_CONTRACT](SHARED_CONTRACT.md) §3
- Input → Output: fragment → file
- Thư mục: scripts/deployment/, configs/routers/
- Dependency: A06
- Acceptance / test: unit test gộp, trùng, xung đột
- Handoff: giao B định dạng Fragment

## Mạng

### A12 — Deploy IP addressing

`P0` · VM · **BLOCKED** · 2-4 h

- Đọc: [05](architecture/05_IP_ADDRESSING_PLAN.md)
- Input → Output: template → netplan
- Thư mục: configs/hosts/, scripts/deployment/
- Dependency: A09, A11
- Acceptance / test: TC-IP-01, TC-IP-02, TC-MGMT-02
- Handoff: báo CP3

### A13 — RIP

`P0` · VM · **BLOCKED** · 2-3 h

- Đọc: [09](protocols/09_IGP_DESIGN.md)
- Input → Output: fragment → RIB
- Thư mục: configs/routers/, scripts/routing/
- Dependency: A12
- Acceptance / test: TC-RIP-01
- Handoff: —

### A14 — OSPF và static 10.2/16

`P0` · VM · **BLOCKED** · 2-3 h

- Đọc: [09](protocols/09_IGP_DESIGN.md)
- Input → Output: fragment → RIB
- Thư mục: configs/routers/
- Dependency: A12
- Acceptance / test: TC-OSPF-01
- Handoff: static cần cho multicast của B

### A15 — eBGP và iBGP

`P0` · VM · **BLOCKED** · 4-6 h

- Đọc: [10](protocols/10_BGP_DESIGN.md)
- Input → Output: fragment → session
- Thư mục: configs/routers/
- Dependency: A13, A14
- Acceptance / test: TC-BGP-01..04
- Handoff: —

### A16 — Kiểm end-to-end

`P0` · VM · **BLOCKED** · 2-4 h

- Đọc: [18](18_TEST_PLAN.md)
- Input → Output: lab → evidence
- Thư mục: tests/connectivity/, tests/routing/
- Dependency: A15, B05
- Acceptance / test: TC-E2E-01
- Handoff: **CP4: B bắt đầu trên mạng thật**

### A17 — Peering policy

`P1` · VM · **BLOCKED** · 3-5 h

- Đọc: [11](protocols/11_PEERING_POLICY.md)
- Input → Output: scenario → đường đi
- Thư mục: scripts/routing/, tests/peering/
- Dependency: A16
- Acceptance / test: TC-PEER-01, TC-POL-01..04
- Handoff: scenario controller cho B

### A18 — Failover

`P1` · VM · **BLOCKED** · 1-3 h

- Đọc: [11](protocols/11_PEERING_POLICY.md)
- Input → Output: SC-P3, SC-P4 → evidence
- Thư mục: scripts/routing/, tests/peering/
- Dependency: A17
- Acceptance / test: TC-FO-01
- Handoff: —

### A19 — Tích hợp fragment của B

`P1` · Integrated · **BLOCKED** · 2-5 h

- Đọc: [SHARED_CONTRACT](SHARED_CONTRACT.md) §3
- Input → Output: fragment PIM, VPN, tc → deploy
- Thư mục: scripts/deployment/
- Dependency: A16, B10, B14
- Acceptance / test: regression TC-E2E-01
- Handoff: cùng B

### A20 — Integration và offline verification

`P0` · Integrated · **BLOCKED** · 3-6 h

- Đọc: [17](deployment/17_OFFLINE_DEMO.md)
- Input → Output: lab đủ → tổng duyệt
- Thư mục: docs/, results/summary/
- Dependency: A19, B19
- Acceptance / test: TC-OFF-01
- Handoff: cả hai

## Làm được ngay (không cần VM)

A03, A04 (trừ danh sách gói cuối), A06, A07, A10, A11.

## Phải giao cho Member B

Interface `Inventory`, `Executor`, `Fragment` (sau A06, A10, A11); tóm tắt guest audit (A01); golden image + checksum (sau A05); script provision/bootstrap (A08, A09); baseline routing đã PASS (A16).
