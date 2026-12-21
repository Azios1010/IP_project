# 01 — Project requirements

Mục tiêu: chốt cái gì phải làm. Phạm vi: yêu cầu và ràng buộc; cách làm nằm ở các tài liệu thiết kế. Traceability: [02](02_GRADING_CHECKLIST.md).

## Mục tiêu và scope

Xây một backbone Internet giả lập trên VirtualBox gồm 3 AS, chứng minh được routing, peering policy, VPN, multicast và QoS, demo offline, dựng lại được trên laptop thứ hai.

**Out of scope:** IPv6; MPLS L3VPN (trừ khi giảng viên yêu cầu); BGP route reflector/confederation; high availability ngoài peering fallback; dịch vụ DNS/DHCP; giao diện web; cloud.

## Functional requirements `[REQUIREMENT]`

| ID | Yêu cầu |
|---|---|
| REQ-01 | 3 AS; Tier 1 làm trung gian giữa 2 ISP; ban đầu hai ISP không kết nối trực tiếp |
| REQ-02 | Mỗi AS có 3 router, đúng physical topology của đề |
| REQ-03 | Mỗi AS chạy IGP (ISP1 RIP, ISP2 OSPF, Tier 1 OSPF) |
| REQ-04 | BGP giữa các AS |
| REQ-05 | Mỗi ISP nối 2 mạng Home/Office, mỗi mạng 1 PC (4 PC) |
| REQ-06 | Quy hoạch và cấu hình IP cho mọi thiết bị |
| REQ-07 | Mọi PC ping được nhau |
| REQ-08 | Hai ISP thiết lập direct peering |
| REQ-09 | BGP policy chọn đi qua peering hoặc qua Tier 1, có cách kiểm chứng |
| REQ-10 | PC tham gia Internet TV bằng multicast |
| REQ-11 | Nguồn phát không biết trước, thuộc Tier 1, có thể thay đổi |
| REQ-12 | 4 flow đồng thời bằng iperf: PC1→PC3, PC2→PC4, R2→R7, R4→R6 |
| REQ-13 | Đảm bảo tốc độ cho PC1→PC3 và PC2→PC4 |
| REQ-14 | VPN (chỉ xuất hiện trong thang điểm, chưa mô tả) |

## Non-functional requirements (mục tiêu của nhóm, không phải đề bài)

| ID | Yêu cầu |
|---|---|
| NFR-01 | Demo hoàn toàn offline, không phụ thuộc Wi-Fi/cloud/mạng trường |
| NFR-02 | Tái tạo được trên laptop thứ hai từ Git + base image chia sẻ riêng |
| NFR-03 | Chạy đủ 14 VM trong giới hạn RAM/disk ở [07](../architecture/07_RESOURCE_BUDGET.md) |
| NFR-04 | Repo public không chứa secret, dữ liệu cá nhân, VM image |
| NFR-05 | Mọi thành phần giải thích được khi bảo vệ |
| NFR-06 | Automation idempotent, không đụng VM ngoài project |

## Ràng buộc

- **Kỹ thuật:** VirtualBox; guest Ubuntu 20.04 `[ASSUMPTION]`; routing bằng FRR `[PENDING VERIFICATION]`; không thêm router trung gian.
- **Tài nguyên `[VERIFIED` lúc audit`]`:** 6 core/12 thread, 15.21 GiB RAM, ổ D còn khoảng 19 GiB, ổ C còn khoảng 41 GiB, VBS bật (VirtualBox chạy trên Hyper-V backend).
- **Cộng tác:** 2 người, 2 coding agent; interface chung chốt trước ([19](../19_TEAM_DEVELOPMENT_PLAN.md)).
- **Tải phần mềm:** chưa được phép; cần quyết định trước khi dựng base ([OPEN_QUESTIONS](../OPEN_QUESTIONS.md)).

## Điểm chưa rõ và câu hỏi cho giảng viên

| # | Câu hỏi | Giả định tạm |
|---|---|---|
| Q1 | VPN giữa thực thể nào, có bắt buộc mã hóa, công nghệ nào? | GRE over IPsec giữa LAN PC1 và PC3 ([12](../protocols/12_VPN_DESIGN.md)) |
| Q2 | Mức băng thông "đảm bảo" và capacity đường truyền? | C=20 Mbps, F1=F2 class rate 7 Mbps, hai traffic profile ([14](../protocols/14_QOS_DESIGN.md)) |
| Q3 | Bắt buộc iperf2 hay iperf3? Multicast có được dùng công cụ khác? | iperf2 |
| Q4 | "Nguồn thay đổi" là đổi IP, đổi vị trí hay cả hai? | Cả hai |
| Q5 | Có yêu cầu RIPng/IPv6 hay chỉ IPv4? | Chỉ IPv4, RIPv2 |
| Q6 | Dùng static RP và một PIM domain xuyên 3 AS được chấp nhận? | Có |
| Q7 | Direct peering có phải tắt được trong demo? | Có, tắt bằng BGP neighbor shutdown |
