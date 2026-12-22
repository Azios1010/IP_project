# Demo mạng IP trên VMware

## Bật và tắt lab

Trong PowerShell, chạy từ repository. Tài khoản được hỏi là tài khoản Linux của các VM lab.

```powershell
python -m scripts.vmware.multicast start
```

`start` bật 9 router, 4 PC và TV. Khi thử peering, VPN hoặc QoS, TV có thể tắt để dành RAM. Chạy từng bộ kiểm tra theo thứ tự vì peering và QoS cùng thay đổi chính sách chọn đường. Sau buổi demo, chạy `python -m scripts.vmware.multicast stop` để tắt mềm các VM.

Các VM đã có cấu hình IP, FRR, PIM và công cụ kiểm tra. Từ trạng thái tắt, chỉ cần chạy `start` rồi chạy lệnh `check` của từng phần bên dưới.

Các công cụ VMware chọn tệp VMX theo inventory local. Có thể đối chiếu mục **Configuration file** của tab PC3 với inventory để chắc chắn đang mở PC3 của lab. [Thiết lập inventory](docs/deployment/VMWARE_LAB.md)

Để kiểm tra nhanh trước khi bảo vệ, chạy `python -m scripts.vmware.baseline check` ở `SC-P0`. Lượt cuối đạt **120/120**, gồm địa chỉ, láng giềng IGP/BGP, 12 chiều ping giữa các PC và đường PC1 → PC3 qua Tier 1. Để hiện riêng đường đi trên PC1, dùng `sudo traceroute -I -n -N 1 -z 100 10.3.1.10`. Các probe cách nhau 100 ms để hạn chế mất phản hồi ICMP khi kiểm tra nhiều hop. `.runtime/baseline/live-check.json`

## Routing và peering

```powershell
python -m scripts.vmware.peering check
```

| Scenario | Quan sát tại R2 cho tuyến đến ISP #2 | Giải thích |
| --- | --- | --- |
| `SC-P0` | `65000 65020` qua `to-r4` | BGP trực tiếp R2–R7 ở trạng thái shutdown. |
| `SC-P1` | `65020` qua `to-r7` | LOCAL_PREF peering 200 cao hơn transit 100. |
| `SC-P2` | `65000 65020` qua `to-r4` | LOCAL_PREF transit 100 cao hơn peering 50 và được xét trước độ dài AS_PATH. |
| `SC-PA` | R2 đi trực tiếp, R7 đi qua Tier 1 | Hai chiều chọn đường độc lập. |
| `SC-P3` → `SC-P4` | Rơi về Tier 1 rồi quay lại `to-r7` | Tắt/bật link data L04 từ hai guest VMware để thử failover. |

Chọn riêng một tình huống bằng `python -m scripts.vmware.peering scenario SC-P2`. Trong console R2, trình bày `sudo vtysh -c 'show bgp ipv4 unicast 10.3.0.0/16'` và `ip route get 10.3.1.10`. Kịch bản failover bắt đầu từ P1 rồi áp P3/P4. Bộ kiểm tra tự trả `SC-P0` sau khi chạy. [Thiết kế peering](docs/protocols/11_PEERING_POLICY.md)

Card ở hai đầu L04 dùng VMXNET3 trên LAN Segment `ipn-L04`. Khi script áp `SC-P0`, nó hạ hai cổng L04 trong Linux và đặt phiên eBGP trực tiếp ở trạng thái shutdown.

Lượt đo trên VMware với VMXNET3 chuyển đúng cả 6 trạng thái. Ping 0,2 giây/lần mất tối đa **2 probe liên tiếp**, tương ứng 0,4 giây theo chu kỳ đo. Cả R2 và R7 quảng bá đúng aggregate đã định cho peer và transit. `.runtime/peering/live-check.json`

## VPN site-to-site

```powershell
python -m scripts.vmware.vpn check
```

Đề hiện chỉ ghi VPN ở mốc 8. Lab dùng phương án trong thiết kế nhóm là **GRE over IPsec** giữa loopback R1 và R8, nối LAN PC1 với LAN PC3, theo chế độ ESP transport với strongSwan IKEv2. Các địa chỉ overlay là `172.16.0.1` và `172.16.0.2`. [Thiết kế VPN](docs/protocols/12_VPN_DESIGN.md) · [GRE và IPsec transport](https://docs.strongswan.org/docs/6.1/features/routeBasedVpn.html)

1. `ip route get 10.3.1.10` ở R1 chỉ đến `gre-vpn`. `ip route get 10.3.255.8` chỉ đến `to-r2` vì đây là địa chỉ đầu xa của underlay.
2. `sudo ipsec status ipnet-gre` báo IKEv2 `ESTABLISHED` và CHILD_SA `INSTALLED`. `sudo ip -s xfrm state list nokeys` hiển thị bộ đếm tăng khi gửi ping.
3. Capture trên R2 thấy ESP tại `to-r7` ở P1 và `to-r4` ở P2. Sau khi tắt VPN, capture thể hiện ICMP giữa hai PC trên đường đang dùng.

Để thao tác tay, dùng `python -m scripts.vmware.vpn up --underlay peering`, `python -m scripts.vmware.vpn status`, rồi `python -m scripts.vmware.vpn down`. Để bảo vệ khóa IPsec, bản cấu hình cục bộ và hai VM endpoint giữ PSK ngoài Git. Tắt VPN trước khi đo QoS.

Qua lượt kiểm tra, bộ đếm ESP trên R1 tăng từ **360 lên 4.648 byte** và capture thấy ESP trên cả hai tuyến. Sau khi gỡ VPN, ping chạy lại theo routing thông thường. `.runtime/vpn/live-check.json`

## Multicast

```powershell
python -m scripts.vmware.multicast check --peering-regression --move-source
```

PC tham gia group `239.1.1.1`, UDP `5500`. R5 là RP tĩnh tại `10.2.255.5`. R8 cho thấy group qua IGMP và bảng `(S,G)` sau khi TV phát. Mở bảng multicast trên R7 để chỉ ra một cổng vào và hai nhánh ra khi PC3/PC4 cùng tham gia. Đổi nguồn TV sang địa chỉ thay thế tại R5 rồi sang R4/R6, giữ cùng receiver trên PC3. [Thao tác và cách đọc kết quả](LENH_DEMO_TREN_VM.md#4-multicast-tv-và-đổi-nguồn)

Ở R5, `sudo vtysh -c 'show ip pim rp-info'` cần có `I am RP: yes` cho RP `10.2.255.5`. PIM được bật trên `lo` của R5 để `pimd` nhận địa chỉ này và xử lý PIM Register khi nguồn nằm trên R4 hoặc R6. [Cách FRR 7.2 nhận địa chỉ RP cục bộ](https://github.com/FRRouting/frr/blob/frr-7.2/pimd/pim_rp.c#L281-L319) · [Xử lý PIM Register](https://github.com/FRRouting/frr/blob/frr-7.2/pimd/pim_register.c#L300-L367)

Lượt kiểm tra qua cả bốn nguồn `.10` và `.20` tại R5, `10.2.11.10` tại R4 và `10.2.12.10` tại R6. Khi đổi chính sách BGP P1 → P2 → P0, PC3 tiếp tục nhận và cây multicast vẫn đi qua Tier 1. Khi tất cả PC rời nhóm, TV vẫn gửi và bảng multicast của R5 hết nhánh ra. Lượt này có HTB hoạt động trên R4 ở trạng thái tải thấp. `.runtime/multicast/live-check.json`

## QoS

```powershell
python -m scripts.vmware.qos --path tier1
python -m scripts.vmware.qos --path peer --profile A
```

Chạy `iperf` UDP với đúng 4 flow trong `topology/qos_classes.csv`. Mỗi phép đo so FIFO với HTB tại cùng cổng egress và capacity **20 Mbit/s**. Đường Tier 1 dùng R4 `to-r5`, đường peering dùng R2 `to-r7`. F4 luôn đi trong Tier 1, nên chỉ F1, F2, F3 cạnh tranh ở shaper peering.

Trên router đang shape, lệnh `tc -s class show dev to-r5` hoặc `tc -s class show dev to-r7` hiện counter và backlog. F1/F2 có hai class `1:20` và `1:30`, mỗi class `rate 7mbit`; các bản ghi nhận UDP cho biết goodput và loss. Profile A gửi 6 Mbit/s mỗi flow ưu tiên để kiểm tra bảo vệ ứng dụng. Profile B gửi 10 Mbit/s mỗi flow ưu tiên để kiểm tra mức băng thông được cấp khi đủ tải. Đọc cả cột hợp lệ và ngưỡng của từng run trong log. [Thiết kế và ngưỡng QoS](docs/protocols/14_QOS_DESIGN.md) · [Cách HTB phân bổ rate và ceil](https://man7.org/linux/man-pages/man8/tc-htb.8.html)

Bản xem nhanh dùng `--repeats 1 --warmup 5 --seconds 15` và ghi vào file `*-preview.json`. Bản mặc định warm-up 10 giây và đo 60 giây mỗi lượt. Dùng `--resume` với cùng các tham số để tiếp tục một lượt đo đầy đủ bị gián đoạn. Giữ máy demo rảnh trong phép đo. Sau test, script gỡ qdisc của lab và trả peering về `SC-P0`.

### Kết quả qua Tier 1

Đường chưa shape đạt **78,78 Mbit/s** sau warm-up. Các class F1–F4 và class điều khiển tăng counter đúng ở lượt tải thấp. Bảng sau dùng trung vị goodput của 5 lượt hợp lệ ở mỗi ô, tính bằng Mbit/s.

| Profile | Hàng đợi | F1 trung vị (min–max) | F2 trung vị (min–max) |
| --- | --- | --- | --- |
| A | FIFO | 3,409 (2,907–3,645) | 3,458 (2,660–3,563) |
| A | HTB | **6,000** (6,000–6,000) | **6,000** (6,000–6,000) |
| B | FIFO | 4,729 (4,647–4,915) | 4,507 (3,751–4,628) |
| B | HTB | **7,761** (7,745–7,770) | **7,755** (7,741–7,781) |

F1/F2 loss 0% trong các lượt HTB hợp lệ của profile A. Trong profile B, hai class vượt mức tối thiểu nhờ mượn phần băng thông dư. Có 21 lượt được lưu, trong đó một lượt B/HTB vượt ngưỡng CPU và được đo bù. Theo dõi trên R4 ghi nhận 400 mẫu BGP `Established`, OSPF `Full` và còn đủ hai láng giềng PIM, với bộ đếm kết nối BGP giữ nguyên. `.runtime/qos/tier1-live.json` · `.runtime/qos/tier1-control-health.jsonl`

Ở bài `TC-QOS-06`, F1/F2 chạy xuyên suốt và nhận khoảng 9,65 Mbit/s trước khi F3/F4 bắt đầu. Khi có thêm F3/F4, F1/F2 vẫn nhận khoảng 7,75 Mbit/s. Sau khi F3/F4 dừng, F1/F2 lại mượn phần băng thông rảnh và đạt khoảng 9,66 Mbit/s. `.runtime/qos/tier1-borrowing-live.json`

### Kết quả qua peering

Sau khi đổi L04 sang VMXNET3, đường chưa shape đạt **80,00 Mbit/s** sau warm-up 30 giây. Trong lượt đo có shaper, script tăng bộ đệm gửi của `iperf` cho F3 trên R2 để luồng phát tại router đưa đủ tải vào hàng đợi egress. Tổng tải gửi F1–F3 khi đo xấp xỉ **27 Mbit/s**. F4 vẫn nhận 15 Mbit/s trên Tier 1. Script khôi phục giới hạn bộ đệm của hệ điều hành sau phép đo.

| Profile A | F1 trung vị (min–max), Mbit/s | F2 trung vị (min–max), Mbit/s | Loss trung vị F1 / F2 |
| --- | --- | --- | --- |
| FIFO | 4,078 (3,939–4,398) | 3,825 (3,277–4,599) | 32,105% / 36,254% |
| HTB | **6,000** (6,000–6,000) | **6,000** (6,000–6,000) | **0% / 0%** |

Bảng dùng 5 lượt hợp lệ mỗi cấu hình. Một lượt FIFO bị loại vì máy Windows chạm 92% CPU và được đo bù. Các lượt hợp lệ có backlog và drop ở shaper. BGP và PIM ổn định trong 130 mẫu trên R2. `.runtime/qos/peer-live.json` · `.runtime/qos/peer-local-socket-diagnostic.json`
