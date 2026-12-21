# Decision log

Status: ACCEPTED (tự quyết bằng lập luận), PROVISIONAL (chờ kiểm chứng/người dùng).

| ID | Context | Options | Selected | Rationale | Consequences | Status | Pending |
|---|---|---|---|---|---|---|---|
| D-01 | ASN | tùy private | 65010 / 65000 / 65020 | dễ nhớ, private | — | ACCEPTED | — |
| D-02 | IP plan | nhiều | octet 2 theo AS | tổng hợp /16 | — | ACCEPTED | — |
| D-03 | Quảng bá BGP | từng /24; aggregate | 1 aggregate/AS + Null0 | bảng nhỏ, TV dời không đổi BGP | không policy theo LAN | ACCEPTED | — |
| D-04 | Đường ra trong ISP | default; redistribute | default từ R2, R7 | một điểm ra | access router không biết route cụ thể | ACCEPTED | hành vi ripd |
| D-05 | Transit Tier 1 | full mesh; R4–R6 | iBGP full mesh | tránh blackhole ở R5 | 3 session | ACCEPTED | — |
| D-06 | Chọn đường | LP; weight; prepend | LOCAL_PREF | chuẩn, lan trong AS | không điều khiển chiều vào | ACCEPTED | — |
| D-07 | Management | host-only; NAT; guestcontrol | host-only + firewall | không Internet ngoài ý muốn | phải lọc L2 chung | PROVISIONAL | adapter trên máy 2 |
| D-08 | NIC | virtio; e1000 | virtio-net | ít CPU | cần driver | PROVISIONAL | TC-ENV-04 |
| D-09 | Map interface | tên cố định; MAC | MAC + netplan set-name | không phụ thuộc enp0sX | phải quản MAC | PROVISIONAL | netplan |
| D-10 | TV attach / dời | 1 LAN; 3 LAN | L14 mặc định, L15/L16 thay thế | dời vị trí không thêm router | R4, R6 thêm NIC | ACCEPTED | — |
| D-11 | Multicast | SSM, DM, static, SM | PIM-SM ASM, static RP R5 | nguồn chưa biết | một PIM domain | PROVISIONAL | pimd, RPF qua default |
| D-12 | VPN | GRE, IPIP, IPsec, WG | GRE over IPsec R1–R8, modular | có mã hóa, routing được | MTU | PROVISIONAL | giảng viên, công cụ |
| D-13 | QoS | PRIO, TBF, HTB | HTB + control class | guarantee + borrowing | cần cấu hình R4 và R2 | PROVISIONAL | sch_htb |
| D-14 | Công cụ tải | iperf2; iperf3 | iperf2 | multicast + unicast | — | PROVISIONAL | package |
| D-15 | rp_filter router | 0, 1, 2 | 0 | đường bất đối xứng | giảm chống spoof (lab) | ACCEPTED | — |
| D-16 | Base | dùng VM cũ; golden | golden riêng (full clone), linked clones | không đụng lab cũ | +~4.6 GiB | PROVISIONAL | FRR |
| D-17 | Chỗ đặt golden và clone (máy Member A) | D; C | D | người dùng quyết 2026-12-21; máy này chỉ cấu hình, không demo | ổ chật hơn (đo 2026-12-21: D trống ~20 GiB) | ACCEPTED | máy demo quyết riêng |
| D-18 | RAM | A, B, C | 512 MiB đồng loạt rồi mới giảm | chưa đo | ~2 GiB dư | PROVISIONAL | TC-RES-01 |
| D-19 | Source of truth | md; csv | như docs/README | theo yêu cầu đề | phải đồng bộ | ACCEPTED | — |
| D-20 | Automation | PowerShell; Python | Python CLI | dễ tái lập, SSH tốt | cần dependency SSH | PROVISIONAL | đóng gói offline |
| D-21 | QoS experiment | một profile; hai profile | profile A (bảo vệ) và B (phân bổ) | A không chứng minh được 7M | 2 lần đo | ACCEPTED | số đo |
| D-22 | Đối chứng QoS | đổi nhiều biến; một biến | QOS-BASE và QOS-HTB cùng pfifo, cùng queue budget; FQ-CoDel tách riêng | so sánh công bằng | thêm cấu hình optional | ACCEPTED | — |
| D-23 | Bootstrap | DHCP generic; console; GuestControl | DHCP theo name glob, chỉ cắm cable mgmt | không cần biết tên/MAC | cần DHCP server host-only | PROVISIONAL | TC-BOOT |
| D-24 | SSH trên golden chia sẻ | key trong image; password SSH; cá nhân hóa local | cá nhân hóa local rồi niêm phong | không phát tán key | thêm một bước | ACCEPTED | — |
| D-25 | RPF access router | default; static | static 10.2.0.0/16 | bớt phụ thuộc FRR | thêm 4 dòng config | ACCEPTED | TC-MC-08 |
| D-26 | Dời TV | hot; cold | tắt TV rồi đổi NIC | tái lập được | có downtime | ACCEPTED | — |
| D-27 | Cấu hình FRR chung | một file; fragment | fragment theo owner + assembler | tránh xung đột | phải viết assembler | ACCEPTED | `vtysh` check |
| D-28 | Evidence public | commit kết quả; 3 tầng | raw local, sanitized, summary | repo public | bước sanitize | ACCEPTED | — |
