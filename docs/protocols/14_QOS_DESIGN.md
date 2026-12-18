# 14 — QoS design

## Level 1

Đường hẹp chỉ tắc khi xe vào nhiều hơn xe ra. QoS không làm đường rộng thêm; nó quyết định **ai đi trước khi tắc**. Muốn chứng minh QoS thì phải tạo tắc thật.

## 14.1 Đường đi của 4 flow

| Flow | Source IP | Destination IP | Protocol | Src port | Dst port | Tier 1 preferred (SC-P0/P2) | Peering preferred (SC-P1) |
|---|---|---|---|---|---|---|---|
| F1 | 10.1.1.10 | 10.3.1.10 | UDP (TCP biến thể) | ephemeral | 5001 | L10 L01 L03 L05 L06 L07 L08 L12 | L10 L01 L04 L08 L12 |
| F2 | 10.1.2.10 | 10.3.2.10 | UDP | ephemeral | 5002 | L11 L02 L03 L05 L06 L07 L09 L13 | L11 L02 L04 L09 L13 |
| F3 | 10.1.255.2 | 10.3.255.7 | UDP | ephemeral | 5003 | L03 L05 L06 L07 | L04 |
| F4 | 10.2.255.4 | 10.2.255.6 | UDP | ephemeral | 5004 | L05 L06 | L05 L06 |

SC-P0 (không peering) là baseline và đi giống P2.

- Tier 1: **L05 (R4→R5) chứa cả 4 flow** → bottleneck chung.
- Peering: F1, F2, F3 gặp nhau ở **R2 → R7 (L04)**; **F4 không cạnh tranh với ai**. Không được nói F4 gây áp lực lên F1/F2 trong kịch bản này.
- F3 dùng loopback. Nếu dùng địa chỉ L04 thì luôn đi trực tiếp bất kể policy.

## 14.2 Bottleneck

| | Q1 (SC-Q1) | Q2 (SC-Q2) |
|---|---|---|
| Router / egress | R4 `to-r5` | R2 `to-r7` |
| Chiều | R4 → R5 | R2 → R7 |
| Capacity C (shaper) | 20 Mbit/s | 20 Mbit/s |
| Flow cạnh tranh | F1 F2 F3 F4 | F1 F2 F3 |

Capacity tạo bằng shaper vì link ảo quá nhanh. Các link khác không shape. Chiều ngược (ACK/report) không shape. F4 sinh ngay trên R4 vẫn đi qua qdisc egress của R4.

## 14.3 Cơ chế

| Cơ chế | Đánh giá |
|---|---|
| FIFO | Không bảo đảm; dùng làm đối chứng |
| PRIO (strict) | Có thể starve lớp thấp |
| TBF | Shape một lớp, không chia bảo đảm |
| **HTB** | Guarantee (`rate`), trần (`ceil`), borrowing: **chọn** `[PENDING sch_htb]` |
| FQ-CoDel | Leaf tốt cho chia đều và giảm trễ; không tự bảo đảm |
| DSCP | Cần khi header trong bị che (tunnel); ở đây phân loại theo IP |

```mermaid
graph TD
  R["1: htb root, default 60"] --> P["1:1 rate=ceil=20Mbit"]
  P --> C["1:10 control 1M prio 0"]
  P --> A["1:20 F1 7M prio 1"]
  P --> B["1:30 F2 7M prio 1"]
  P --> D["1:40 F3 2M prio 2"]
  P --> E["1:50 F4 2M prio 2"]
  P --> F["1:60 default 1M prio 3"]
```

| Class | rate | ceil | Phân loại (u32) | Leaf |
|---|---|---|---|---|
| control | 1M | 20M | OSPF (89), PIM (103), IGMP (2), TCP 179, DSCP CS6 | pfifo |
| F1 | 7M | 20M | src 10.1.1.10 dst 10.3.1.10 | pfifo limit 50 |
| F2 | 7M | 20M | src 10.1.2.10 dst 10.3.2.10 | pfifo limit 50 |
| F3 | 2M | 20M | src 10.1.255.2 dst 10.3.255.7 | fq_codel |
| F4 | 2M | 20M | src 10.2.255.4 dst 10.2.255.6 | fq_codel |
| default | 1M | 20M | còn lại (ICMP, multicast) | fq_codel |

Tổng `rate` = 20M = C. `prio` chỉ quyết định thứ tự **mượn** phần dư, không tạo strict priority vì mỗi class vẫn được rate của mình. Control class để routing protocol không bị rớt khi tắc (nếu không, BGP/OSPF có thể mất adjacency giữa thí nghiệm). Multicast TV nằm ở default: nếu demo đồng thời TV và QoS, thêm class riêng và giảm F3/F4.

**Đối chứng (OFF):** cùng HTB root, 1:1 = 20M và **cùng control class**, còn mọi data traffic vào **một** class pfifo duy nhất (rate 19M, không phân loại). Khác biệt duy nhất giữa OFF và ON là phân lớp data. Nếu bỏ control class ở OFF, quá tải ~2×C có thể làm rớt hello/keepalive (BGP hold 9s), đường đi đổi giữa phép đo và phép so sánh mất giá trị.

## 14.4 Tham số thí nghiệm `[DESIGN DECISION, ví dụ cấu hình được]`

| Tham số | Giá trị |
|---|---|
| Offered F1, F2 (UDP payload, 1470 B) | 6 Mbit/s mỗi flow |
| Offered F3, F4 | 15 Mbit/s mỗi flow |
| Tổng offered | ~42 Mbit/s, khoảng 2×C |

F1 offered 6M tương ứng ~6.2M ở mức frame, thấp hơn guarantee 7M nên kỳ vọng gần như không mất. Khi FIFO, mỗi flow được chia xấp xỉ theo tỉ lệ offered, F1 khoảng 3M: chênh lệch đủ rõ (kỳ vọng lý thuyết, không phải số đo).

| Khái niệm | Nghĩa |
|---|---|
| Configured bandwidth | `rate` của shaper (tính cả header Ethernet) |
| Offered load | tốc độ sender đẩy (`-b`, payload) |
| Guaranteed class rate | mức HTB cam kết |
| Goodput | payload receiver đo được (~97% configured với gói 1470 B) |

## 14.5 Phương pháp

| Bước | Thí nghiệm |
|---|---|
| E0 | Không shaper, một flow: đo trần đường đi, phải ≥ 3×C |
| E1 | Từng flow riêng với shaper |
| E2 | 4 flow, offered thấp (tổng < C): không mất |
| E3 | 4 flow quá tải, FIFO |
| E4 | 4 flow quá tải, HTB (cùng C, cùng offered) |
| E5 | Lặp E3/E4 trên đường peering |
| E6 | F3/F4 bật/tắt giữa chừng: F1/F2 ổn định; phần dư được mượn |

Warm-up 10 s, đo 60 s, lặp 5 lần, lấy median và min/max. Đồng bộ: script start server trước, start 4 client cách nhau < 1 s, bỏ 10 s đầu. UDP để chứng minh guarantee (offered cố định); TCP là phần phụ để xem chia sẻ. Đo **tại receiver**: throughput, loss, jitter; `tc -s class show` trước/sau; host CPU và guest softirq. Fairness F3 vs F4: tỉ lệ hoặc Jain index.

**Loại trừ CPU bottleneck:** E0 đạt ≥ 3×C; drop đếm được ở class của shaper chứ không ở NIC; host CPU < 85%; E2 không mất gói. Sai một điều thì kết quả không hợp lệ. Cân nhắc tắt GRO/GSO/TSO trên router `[PENDING ethtool]`.

**Tiêu chí đề xuất (không phải rubric chính thức):** E4: F1, F2 goodput ≥ 95% offered (≥ 5.7 Mbit/s), loss ≤ 2%, ở cả 5 lần. E3: F1 và F2 thấp hơn rõ (≤ 70% offered). Không đạt E3 nghĩa là chưa có congestion.

## Bảng kết quả (để trống, chưa đo)

| Run | Scenario | Flow | Offered | Goodput | Loss | Jitter | Drops ở class |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

## Lỗi thường gặp và kiến thức

| Lỗi | Dấu hiệu |
|---|---|
| Shape sai chiều/interface | counter class = 0 |
| Filter không khớp (source khác dự kiến) | traffic vào default |
| Offered thấp | E3 không mất gói |
| Offload làm gói siêu lớn | rate dao động |

Cần hiểu: shaping vs policing; guarantee vs priority; vì sao phải giữ cùng capacity khi so sánh.
