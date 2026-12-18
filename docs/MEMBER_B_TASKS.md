# Member B tasks

Role: network services và testing lead. Đọc trước: [START_HERE](START_HERE.md), [SHARED_CONTRACT](SHARED_CONTRACT.md). Không dựng topology khác.

Quy ước: **Offline** = làm ngay không cần VM; **VM** = cần người dùng cho phép tạo/đổi VM; **Partial** = viết và test một phần được; **Integrated** = cần backbone chạy. Effort là giờ người (ước lượng, độ tin cậy thấp), không gồm thời gian agent chạy. Được sửa: chỉ thư mục ghi ở task; ngoài ra theo [SHARED_CONTRACT](SHARED_CONTRACT.md) §7. Mọi task hiện **chưa implement**.

## Group B-Independent (không cần VM)

### B01 — Đọc onboarding

`P0` · Offline · **READY FOR DEVELOPMENT** · 3-4 h

- Đọc: [START_HERE](START_HERE.md), [TEAM_HANDOFF](TEAM_HANDOFF.md)
- Input → Output: repo → ghi chú, câu hỏi
- Thư mục: docs/defense/
- Dependency: —
- Acceptance / test: tự giải thích được topology và 4 flow
- Handoff: gửi câu hỏi cho A

### B02 — Audit laptop thứ hai (read-only)

`P0` · Offline · **READY FOR DEVELOPMENT** · 1-2 h

- Đọc: [07](architecture/07_RESOURCE_BUDGET.md)
- Input → Output: máy → báo cáo local, tóm tắt sạch
- Thư mục: environment_audit/ (local)
- Dependency: —
- Acceptance / test: dùng [prompt audit](prompts/01_MEMBER_B_ENVIRONMENT_AUDIT.md)
- Handoff: gửi A bản tóm tắt

### B03 — Review shared contract

`P0` · Offline · **READY FOR DEVELOPMENT** · 1-2 h

- Đọc: [SHARED_CONTRACT](SHARED_CONTRACT.md)
- Input → Output: tài liệu → phản hồi PR
- Thư mục: (không sửa trực tiếp)
- Dependency: B01
- Acceptance / test: CP0 được cả hai duyệt
- Handoff: chốt CP0

### B04 — Schema kết quả test

`P0` · Offline · **READY FOR DEVELOPMENT** · 2-3 h

- Đọc: [SHARED_CONTRACT](SHARED_CONTRACT.md) §5
- Input → Output: §5 → model và validator
- Thư mục: tests/framework/
- Dependency: B03 (có thể làm song song)
- Acceptance / test: unit test dữ liệu hợp lệ và không hợp lệ
- Handoff: A review

### B05 — Test runner framework

`P0` · Offline · **READY FOR DEVELOPMENT** · 6-10 h

- Đọc: [18](18_TEST_PLAN.md)
- Input → Output: test spec → kết quả, fixture lifecycle
- Thư mục: tests/framework/
- Dependency: B04
- Acceptance / test: unit test setup/teardown, BLOCKED, ERROR
- Handoff: A dùng cho test routing

### B06 — Mock executor và fixture

`P0` · Offline · **READY FOR DEVELOPMENT** · 2-4 h

- Đọc: [SHARED_CONTRACT](SHARED_CONTRACT.md) §6
- Input → Output: output mẫu → FakeExecutor
- Thư mục: tests/framework/
- Dependency: B04
- Acceptance / test: mode=mock được ghi rõ
- Handoff: —

### B07 — Evidence collector và sanitizer

`P1` · Offline · **READY FOR DEVELOPMENT** · 4-6 h

- Đọc: [SHARED_CONTRACT](SHARED_CONTRACT.md) §5
- Input → Output: raw → sanitized, summary
- Thư mục: tests/framework/, results/ (schema)
- Dependency: B04
- Acceptance / test: test loại được MAC, đường dẫn, secret giả
- Handoff: cả hai dùng

### B08 — Traffic profile

`P1` · Offline · **READY FOR DEVELOPMENT** · 1-2 h

- Đọc: [14](protocols/14_QOS_DESIGN.md)
- Input → Output: qos_classes.csv → lệnh dự kiến
- Thư mục: scripts/qos/
- Dependency: A06 hoặc inventory giả
- Acceptance / test: unit test tổng offered, rate
- Handoff: —

## Group B-Partial (viết và test một phần; cần guest để xác nhận)

### B09 — Multicast sender/receiver (Python stdlib, iperf2 nếu guest có)

`P1` · Partial · **READY FOR DEVELOPMENT** · 3-6 h

- Đọc: [13](protocols/13_MULTICAST_DESIGN.md)
- Input → Output: group, bind → log seq và nguồn
- Thư mục: scripts/multicast/
- Dependency: —
- Acceptance / test: loopback trên máy dev, guest sau
- Handoff: —

### B10 — Fragment PIM/IGMP

`P1` · Partial · **BLOCKED (định dạng Fragment)** · 2-4 h

- Đọc: [13](protocols/13_MULTICAST_DESIGN.md)
- Input → Output: services.csv → fragment
- Thư mục: configs/services/
- Dependency: A11
- Acceptance / test: unit test, cú pháp xác nhận trên FRR thật
- Handoff: giao A

### B11 — Multicast test suite

`P1` · Partial · **READY FOR DEVELOPMENT** · 3-5 h

- Đọc: [18](18_TEST_PLAN.md)
- Input → Output: TS-MC → test code
- Thư mục: tests/multicast/
- Dependency: B05, B06
- Acceptance / test: parser mroute/RPF với mẫu
- Handoff: —

### B12 — QoS config generator

`P1` · Partial · **READY FOR DEVELOPMENT** · 3-5 h

- Đọc: [14](protocols/14_QOS_DESIGN.md)
- Input → Output: qos_classes.csv → lệnh tc
- Thư mục: scripts/qos/, configs/services/
- Dependency: B08
- Acceptance / test: golden-file test, TC-QOS-09 sau
- Handoff: giao A

### B13 — FIFO baseline QOS-BASE

`P1` · Partial · **READY FOR DEVELOPMENT** · 1-2 h

- Đọc: [14](protocols/14_QOS_DESIGN.md)
- Input → Output: capacity, queue → lệnh tc
- Thư mục: scripts/qos/
- Dependency: B12
- Acceptance / test: chỉ khác HTB ở class data
- Handoff: —

### B14 — HTB traffic classes và filter

`P1` · Partial · **READY FOR DEVELOPMENT** · 2-4 h

- Đọc: [14](protocols/14_QOS_DESIGN.md)
- Input → Output: class → tc
- Thư mục: scripts/qos/
- Dependency: B12
- Acceptance / test: filter có proto và port, BGP cả hai chiều
- Handoff: —

### B15 — iperf orchestration

`P1` · Partial · **READY FOR DEVELOPMENT** · 3-5 h

- Đọc: [14](protocols/14_QOS_DESIGN.md)
- Input → Output: profile → start/stop 4 flow
- Thư mục: scripts/qos/
- Dependency: B06
- Acceptance / test: test thứ tự và timeout với mock
- Handoff: —

### B16 — Parser kết quả

`P1` · Offline · **READY FOR DEVELOPMENT** · 3-5 h

- Đọc: [14](protocols/14_QOS_DESIGN.md)
- Input → Output: output iperf, tc -s → metric
- Thư mục: tests/framework/, tests/qos/
- Dependency: B04
- Acceptance / test: parser test với mẫu, mẫu thật bổ sung sau
- Handoff: —

### B17 — QoS validity và acceptance checks

`P1` · Offline · **READY FOR DEVELOPMENT** · 2-4 h

- Đọc: [14](protocols/14_QOS_DESIGN.md) §14.6
- Input → Output: metric → VALID/PASS/FAIL/INCONCLUSIVE
- Thư mục: tests/qos/
- Dependency: B16
- Acceptance / test: test mọi nhánh, gồm BASE đạt ngưỡng
- Handoff: —

## Group B-Integrated (cần backbone)

### B18 — VPN module

`P2` · Integrated · **BLOCKED (giảng viên)** · 4-8 h

- Đọc: [12](protocols/12_VPN_DESIGN.md)
- Input → Output: services.csv → tunnel, SA
- Thư mục: scripts/vpn/, tests/vpn/
- Dependency: xác nhận VPN, CP4
- Acceptance / test: TC-VPN-01..04
- Handoff: giao A tích hợp

### B19 — Tích hợp với deployment của A

`P0` · Integrated · **BLOCKED (CP4)** · 6-12 h

- Đọc: [SHARED_CONTRACT](SHARED_CONTRACT.md)
- Input → Output: module → lab
- Thư mục: scripts/, tests/ của B
- Dependency: A16
- Acceptance / test: TC-MC-*, TC-QOS-*
- Handoff: cùng A

### B20 — Offline demo và tài liệu

`P1` · Integrated · **BLOCKED** · 4-8 h

- Đọc: [17](deployment/17_OFFLINE_DEMO.md)
- Input → Output: kết quả → report
- Thư mục: report/, results/summary/
- Dependency: B19
- Acceptance / test: TC-OFF-01, TC-REP-01
- Handoff: cả hai

## Bắt đầu ngay

B01 → B02 → B03 → B04 → B05/B06. Không chờ VirtualBox.

## Cần Member A cung cấp

Interface `Inventory`/`Executor`/`Fragment` (trước khi nối thật; trước đó dùng mock), tóm tắt guest audit, golden image (CP2), baseline routing (CP4).
