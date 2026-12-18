# Phase 1.2 review report

Phạm vi: xử lý independent review và chuẩn bị bàn giao. Mọi kiểm chứng là **tĩnh**. "CONFIRMED AND FIXED" nghĩa là lỗi thiết kế/tài liệu đã sửa, không phải đã chạy đúng.

| ID | Severity | Finding | Evidence | Decision | Files changed | Validation | Residual risk | Status |
|---|---|---|---|---|---|---|---|---|
| REV-01 | HIGH | Offered 6M không chứng minh được 7M | 14 cũ | Profile A và B, ngưỡng riêng, tính overhead | 14, 18, 17, 02, qos_classes.csv | tổng rate, offered | đơn vị iperf, overhead thật | CONFIRMED AND FIXED |
| REV-02 | HIGH | Suy congestion từ việc F1/F2 tụt | 14 cũ: "Không đạt E3 nghĩa là chưa có congestion" | Tách A/B/C; VALID/INVALID, PASS/FAIL/INCONCLUSIVE | 14, 18 | đọc chéo | ngưỡng là đề xuất | CONFIRMED AND FIXED |
| REV-03 | MEDIUM | ON đổi nhiều biến | pfifo + fq_codel | BASE/HTB cùng pfifo, queue 200; FQ tách; filter rõ | 14, qos_classes.csv, scenarios.csv | tổng queue 200 | chia queue theo class | CONFIRMED AND FIXED |
| REV-04 | HIGH | Capture L03 trong khi VPN đi L04 | 12 + SC-VPN (LP 200) | SC-VPN-PEER / SC-VPN-TRANSIT, capture theo path, bộ evidence | 12, 17, 18, scenarios.csv | mô phỏng path | công nghệ VPN chờ giảng viên | CONFIRMED AND FIXED |
| REV-05 | HIGH | Vòng phụ thuộc MAC → netplan → SSH | 06, 08 cũ; 08 cũ còn mâu thuẫn 16 về key trong golden | Stage 0–7, DHCP theo name glob, cá nhân hóa local, TC-BOOT | 08, 15, 16, 18, 03 | đọc chéo | toàn bộ hành vi guest, DHCP server | REQUIRES RUNTIME VERIFICATION |
| REV-06 | MEDIUM | "data0 (alt)", chưa có quy trình dời TV | addressing.csv | tv_profiles.csv, tắt TV khi dời, đo từng pha | tv_profiles.csv, addressing.csv, 05, 06, 13, 18 | IP/gateway theo profile | thời gian thật | CONFIRMED AND FIXED |
| REV-07 | HIGH | RPF dựa vào default route | 13 cũ | Static 10.2/16 ở R1, R3, R8, R9; ma trận RPF | 05, 09, 13, 18 | mô phỏng FIB | pimd/kernel: REQUIRES RUNTIME VERIFICATION | CONFIRMED AND FIXED |
| REV-08 | LOW | Thiếu test aggregate khi mất LAN | 10, 18 cũ | TC-BGP-04; giữ aggregate | 10, 18 | đọc chéo | thời gian RIP rút route | CONFIRMED AND FIXED |
| REV-09 | MEDIUM | Evidence có thể lộ trên repo public | chỉ ignore results/raw | 3 tầng, allowlist, naming | .gitignore, contract, 03, results/ | git check-ignore | sanitizer chưa viết | CONFIRMED AND FIXED |
| REV-10 | LOW | Workflow lỗi thời | 19: "Chưa tạo branch nào" | viết lại | CONTRIBUTING, 19 | đọc chéo | — | CONFIRMED AND FIXED |
| REV-11 | LOW | Chưa có chính sách xuống dòng | cảnh báo CRLF khi commit | .gitattributes, không renormalize | .gitattributes | git check-attr | bản checkout cũ giữ CRLF đến khi checkout lại | CONFIRMED AND FIXED |
| REV-12 | MEDIUM | Cleanup phá điều kiện test sau | VPN-01 gỡ VPN trước VPN-02 | fixture, suite, Restore | 18 | dependency tồn tại, không vòng | chưa có runner | CONFIRMED AND FIXED |
| REV-13 | HIGH | Filter F4 theo IP bắt cả iBGP R4–R6 | cùng cặp loopback | filter proto + port, control trước; ARP vào control | 14, qos_classes.csv, TC-QOS-09 | đọc chéo | cú pháp u32 | CONFIRMED AND FIXED |
| REV-14 | MEDIUM | Ngưỡng RAM 10 GiB không chừa đủ 1.5 GiB khi chạy | 9.05 + 1.5 > 10 | 10.6 GiB | 07, 17 | tính lại | số đo thật | CONFIRMED AND FIXED |
| REV-15 | MEDIUM | Profile `multicast` thiếu PC2, PC4 | TC-MC-03 cần 4 receiver | profile 14 VM | 07, resource_profiles.csv | so CSV | RAM | CONFIRMED AND FIXED |
| REV-16 | LOW | CLI thiếu `bootstrap`; đường dẫn render và thư mục test không thống nhất | 15, 19 | một contract CLI; `.runtime/rendered` | 15, contract, AGENTS | đối chiếu lệnh | chưa implement | CONFIRMED AND FIXED |
| REV-17 | MEDIUM | Hai agent có thể cùng sửa frr.conf | 19 chỉ ghi "A ghép" | fragment + assembler + conflict rule | contract | đọc chéo | assembler chưa viết | CONFIRMED AND FIXED |

## Giữ nguyên

Physical topology, 3 AS, 14 VM, ASN, mọi địa chỉ IP đã cấp, RIPv2/OSPF, iBGP full mesh, eBGP peering, LOCAL_PREF, PIM-SM ASM, HTB, tách management. NIC 5: giữ TC-ENV-04, không đổi chipset chỉ vì GUI.

## Ảnh hưởng

- **A:** thêm static 10.2/16; bootstrap nhiều stage và bước cá nhân hóa golden; sở hữu assembler và executor; TC-BGP-04, TC-BOOT.
- **B:** hai profile QoS, filter mới, fixture test, schema và sanitizer, TV profile.

## Chưa giải quyết

Yêu cầu VPN và băng thông (giảng viên); mọi hành vi guest/FRR/kernel; dung lượng và RAM thật; cấu hình laptop B.

## Điều kiện merge vào `main`

Người dùng review diff; Member B đọc và đồng ý contract (CP0); không có secret/artifact. Không cần runtime test vì chỉ là tài liệu.
