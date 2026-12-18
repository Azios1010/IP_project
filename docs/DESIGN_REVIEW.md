# Design review

Đây là tự kiểm của Phase 1. Sửa đổi sau independent review: [PHASE_1_2_REVIEW](PHASE_1_2_REVIEW.md).

Phạm vi: kiểm tra tĩnh trên tài liệu và CSV. **Không chứng minh mạng chạy được**: không VM, FRR hay packet nào được dùng.

## Kiểm tra bằng tính toán

| Nhóm | Nội dung | Kết quả |
|---|---|---|
| Topology | 3 AS, 9 router (3/AS), 4 PC, 1 TV; đủ link đề bài; không link trùng; chỉ thêm 2 LAN TV dự phòng | đạt |
| NIC | slot liên tục, tên interface không trùng, ≤ 15 ký tự, đầu link khớp | đạt |
| Địa chỉ | không trùng IP, không overlap, không dùng network/broadcast, gateway hợp lệ, đầu link cùng subnet, mgmt tách và ngoài DHCP pool | đạt |
| Đồng bộ | 05 ↔ addressing.csv, 06 ↔ interfaces.csv | đạt |
| Forwarding mô phỏng (SC-P0/P2, P1, PA) | mọi cặp PC, PC↔TV, chiều về của F3/F4, RPF từ 9 router tới RP và TV | đạt; không blackhole; RPF không qua L04 |
| QoS | đường của 4 flow; Tier 1: chung L05, L06; peering: không link nào chung cho cả 4; tổng rate = 20M | khớp 14 |
| Tài liệu | relative link, code fence, test ID không trùng và đều được định nghĩa, quét secret/đường dẫn cá nhân | đạt |

Mô phỏng dựng FIB từ **quy tắc thiết kế** (BFS nội AS, default, aggregate, policy), không chạy thuật toán RIP/OSPF/BGP thật. SC-P3/P4 tương đương P0/P1 về FIB; thời gian hội tụ chưa được đánh giá.

## Lỗi đã phát hiện và sửa

| # | Lỗi | Sửa |
|---|---|---|
| 1 | Ghi 7 BGP session, đúng là 6 | 10, 02, 18 |
| 2 | Đối chứng QoS không có control class: quá tải có thể làm flap BGP/OSPF và đổi đường khi đo | 14: cùng control class ở OFF và ON |
| 3 | Test ID không tồn tại trong checklist; NFR-05/06 thiếu trong matrix | 02 |
| 4 | Bảng route R5 ngụ ý LAN TV dự phòng chỉ quảng bá khi dùng | 09 |
| 5 | Chưa nêu TV phải đổi IP/gateway khi dời | 13 |

## Rủi ro thiết kế còn mở

| Rủi ro | Mức | Xử lý |
|---|---|---|
| FRR/pimd/iperf chưa xác nhận | Cao | OQ-01, 02 |
| pimd/kernel RPF ở access router | Vừa | static 10.2.0.0/16 (đã chọn), TC-MC-08 |
| NIC thứ 5 | Vừa | phương án ở 06 |
| NEM làm QoS dao động | Vừa | capacity thấp, lặp 5 lần |
| Management host-only là L2 chung | Vừa | firewall + TC-MGMT-03 |
| Kích thước golden/clone chỉ là ước lượng | Vừa | guardrail |
| VPN có thể không đúng ý giảng viên | Vừa | hỏi sớm |
| Gói kiểm soát khác (ARP) không qua filter IP của HTB | Thấp | ARP rơi vào default class có rate riêng |
