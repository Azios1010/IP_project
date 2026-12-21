# 17 — Offline demo

Demo không cần Internet, Codex hay chat. Lệnh `ipnet` là PLANNED; mỗi bước phải có lệnh tay dự phòng trong checklist in sẵn.

## Pre-demo (làm trước khi vào phòng)

- Cắm điện, chế độ hiệu năng cao; đóng browser/IDE; tắt update Windows tạm hoãn theo cách người dùng chọn.
- `doctor`: RAM trống ≥ 10.6 GiB, disk ≥ 8 GiB, golden nguyên vẹn, key có sẵn.
- **Ngắt mạng rồi tổng duyệt** ít nhất một lần.
- Start toàn bộ 14 VM trước khi đến lượt (không boot trước mặt giảng viên); giữ SC-P1, shaper tắt.
- Có video/bằng chứng thật đã ghi từ lần chạy trước, ghi rõ thời điểm.

## Kịch bản ngắn 10–15 phút

| Step | Action | Expected output | Explanation | Evidence | Recovery if failed |
|---|---|---|---|---|---|
| 1 | `status` | 14 VM, neighbor lên | 3 AS, 3 IGP, BGP | status | restart daemon trên router lỗi |
| 2 | ping ma trận PC, traceroute PC1→PC3 | 12/12; đi L04 | end-to-end + peering | log | `deploy` lại router lỗi |
| 3 | `scenario SC-P2`, traceroute lại | đi qua R4-R5-R6 | LOCAL_PREF thắng AS_PATH | `show bgp` | soft clear BGP |
| 4 | SC-P1, ping liên tục, ngắt L04 | mất vài gói rồi phục hồi | failover | ping seq | cắm lại cable, SC-P1 |
| 5 | SC-VPN-PEER (nếu được xác nhận) | ping qua tunnel; ESP trên L04 | underlay/overlay | capture ngắn + SA counter | tắt VPN, tiếp tục |
| 6 | PC1, PC3, PC4 join; TV phát | 3 receiver nhận | ASM + RP | mroute | restart sender; kiểm tra RPF |
| 7 | đổi IP nguồn (TV-R5-ALT); nếu còn giờ, dời TV-R4 (**tắt, đổi NIC, boot TV**) | receiver nhận lại mà không đổi cấu hình; S đổi; có gián đoạn | nguồn chưa biết trước | log receiver, thời gian từng pha | trả TV về TV-R5 |
| 8 | SC-Q1-OFF (QOS-BASE), profile A, 4 flow 30s | bằng chứng congestion; F1/F2 thường giảm | tắc thật | report | kiểm tra shaper |
| 9 | SC-Q1-ON (QOS-HTB), cùng tải | F1/F2 về ~offered | HTB bảo vệ; profile B trình bày bằng số liệu đã đo trước | report, `tc -s` | xóa qdisc, áp lại |
| 10 | `collect`, `stop` | poweroff | — | manifest | tắt từng VM |

## Kịch bản đầy đủ 20–30 phút

Thêm: bảng route từng AS và giải thích (IGP + default); R5 có route BGP (vì sao không blackhole); SC-PA bất đối xứng; SC-P0; leave/join multicast, PIM Register khi TV ở R4; QoS trên đường peering (F4 không cạnh tranh, giải thích).

## Thứ tự và thời gian chờ

Chạy phần hội tụ nhanh trước; multicast trước QoS (tránh shaper ảnh hưởng); trong lúc chờ (S,G) cũ hết hạn thì giải thích thay vì đợi.

## Recovery không phá dữ liệu

Reload config → restart FRR trên một VM → ACPI reboot một VM → khởi động lại topology. Không restore snapshot, không xóa VM, không force poweroff trừ khi bạn quyết định.
