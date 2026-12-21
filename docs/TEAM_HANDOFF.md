# Team handoff

## Hiện trạng

Phase 1 (thiết kế) và review độc lập đã xong; Phase 1.2 sửa thiết kế và chuẩn bị bàn giao. Phase 2 chưa bắt đầu. Branch thiết kế: `feature/architecture`; `main` chỉ có skeleton.

**Evidence hiện có:** kiểm tra tĩnh tài liệu và CSV ([DESIGN_REVIEW](DESIGN_REVIEW.md), [PHASE_1_2_REVIEW](PHASE_1_2_REVIEW.md)). Audit host/guest nằm local trên từng máy, không commit. **Chưa có evidence runtime nào.**

## Giả định chưa xác minh

FRR (gồm pimd) và iperf trong guest; kernel multicast và HTB; NIC thứ 5; bootstrap DHCP; netplan `set-name`; dung lượng clone; hiệu năng dưới VBS/Hyper-V; cấu hình laptop B.

## Đang chờ

| Loại | Nội dung |
|---|---|
| Giảng viên | VPN; mức băng thông; iperf2/3; "nguồn thay đổi"; static RP một domain; FRR + VirtualBox có hợp lệ |
| Guest verification | OQ-01, 04-08 ([OPEN_QUESTIONS](OPEN_QUESTIONS.md)) |
| Tài nguyên | ổ đặt golden/clone; cho phép tải gói; DHCP server host-only; RAM laptop B |
| Cộng tác | B đồng ý phân công và contract (CP0); cách chuyển OVA; lịch review |

## Component

Trạng thái: DOCUMENTED, DESIGNED, READY FOR DEVELOPMENT, BLOCKED, IMPLEMENTED, TESTED, VERIFIED.

| Component | Owner | Status | Input required | Deliverable | Dependency | Next action |
|---|---|---|---|---|---|---|
| Requirements, architecture | A+B | DOCUMENTED | B review | contract duyệt | — | CP0 |
| Guest audit | A | BLOCKED | cho phép boot | báo cáo | người dùng | A01 |
| Golden image | A | DESIGNED | audit, tải gói | OVA + SHA-256 | A01 | A04 |
| Loader, validator | A | READY FOR DEVELOPMENT | CSV | module + test | — | A06, A07 |
| SSH executor, assembler | A | READY FOR DEVELOPMENT | contract | interface | A06 | A10, A11 |
| Provisioner, bootstrap | A | BLOCKED | golden | script | A05 | — |
| RIP/OSPF/BGP, peering | A | DESIGNED | lab | mạng PASS | bootstrap | A12+ |
| Test framework, evidence | B | READY FOR DEVELOPMENT | contract | module + unit test | — | B04-B07 |
| Multicast, QoS module | B | READY FOR DEVELOPMENT | CSV, contract | generator, parser | guest để xác nhận | B09, B12 |
| VPN | B | BLOCKED | giảng viên | module | xác nhận | hỏi |
| Offline demo | A+B | DESIGNED | mọi thứ | tổng duyệt | CP9 | — |

## Trả lời nhanh

- **B làm gì ngay?** B01–B09, B11–B17: đọc, audit laptop, framework, mock, parser, generator.
- **B đợi A ở đâu?** Interface Inventory/Executor/Fragment để nối module; golden (CP2) để thử trên guest; baseline routing (CP4) để chạy multicast/QoS thật.
- **A phải giao B:** các interface trên, tóm tắt guest audit, golden + checksum + phiên bản, script provision/bootstrap, commit baseline routing đã PASS.
- **Khi nào chia sẻ golden?** Sau khi TC-ENV-02..04 và TC-BOOT-01..04 PASS và đã khử thông tin ([16](deployment/16_REPRODUCIBILITY.md)); chuyển ngoài Git.
- **Khi nào integration test?** Sau CP4; mỗi lần thêm dịch vụ thì chạy lại connectivity.
- **Khi nào đổi architecture?** Khi có evidence (test fail, guest không hỗ trợ, giảng viên yêu cầu), qua PR cả hai duyệt và ghi [DECISION_LOG](DECISION_LOG.md).
- **Khi nào merge `main`?** Người kia đã review; phạm vi đúng ownership; test liên quan đã chạy hoặc ghi rõ chưa chạy; không secret/artifact. Riêng `feature/architecture`: sau CP0.
