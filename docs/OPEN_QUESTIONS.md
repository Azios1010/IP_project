# Open questions

## Blocking implementation

| ID | Câu hỏi | Ai trả lời |
|---|---|---|
| OQ-01 | Guest có FRR (gồm pimd) và iperf không? | guest verification |
| OQ-02 | Nếu thiếu: có cho tải gói một lần khi dựng golden? | người dùng |
| OQ-03 | Golden và clone đặt ở ổ nào? Máy Member A: ổ D (D-17). Máy demo: chưa quyết | người dùng |

## Blocking specific features

| ID | Câu hỏi | Ảnh hưởng | Ai |
|---|---|---|---|
| OQ-04 | NIC thứ 5 trên R2, R7 có hoạt động? | provisioning | guest/VBox test |
| OQ-05 | Kernel có IP_MROUTE, PIM-SM, SCH_HTB? | multicast, QoS | guest |
| OQ-06 | pimd/kernel dựng đúng cây với static 10.2/16? (default route không còn là phụ thuộc) | multicast | TC-MC-08 |
| OQ-07 | strongSwan có không; `ip xfrm` manual đủ? | VPN | guest |
| OQ-08 | `default-information originate` của ripd khi RIB không có default? | ISP1 | lab |

| OQ-19 | Host-only adapter có DHCP server bật? (nếu chưa, bật là đổi cấu hình VirtualBox, cần cho phép) | bootstrap | người dùng |
| OQ-20 | Phiên bản Python trên hai laptop | test framework | audit |

## Requires instructor clarification

| ID | Câu hỏi |
|---|---|
| OQ-09 | Loại VPN, endpoint, có cần mã hóa? |
| OQ-10 | Capacity và mức băng thông đảm bảo? |
| OQ-11 | iperf2/iperf3; công cụ khác cho multicast? |
| OQ-12 | "Nguồn thay đổi" gồm đổi vị trí? |
| OQ-13 | Static RP, một PIM domain có được chấp nhận? |
| OQ-14 | VirtualBox + FRR có thuộc "môi trường đã được hướng dẫn"? |

## Non-blocking

| ID | Câu hỏi |
|---|---|
| OQ-15 | Cấu hình laptop thứ hai |
| OQ-16 | Kích thước OVA golden |
| OQ-17 | Có giảm được RAM PC xuống 384 MiB? |
| OQ-18 | Có giữ `.gitattributes` ép LF cho file chạy trong guest (nên có, ngoài phạm vi phase này) |

## Requires guest verification

OQ-01, 04, 05, 06, 07, 08; ngoài ra: `set-name` của netplan, `ethtool`, Python 3, hành vi IGMP.
