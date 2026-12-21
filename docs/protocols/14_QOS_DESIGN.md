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
| FIFO | Không bảo đảm; đối chứng |
| PRIO (strict) | Có thể starve lớp thấp |
| TBF | Shape một lớp |
| **HTB** | `rate` (tối thiểu), `ceil`, borrowing: **chọn** `[PENDING sch_htb]` |
| FQ-CoDel | Quản lý hàng đợi; thí nghiệm riêng |
| DSCP | Cần khi header trong bị che; ở đây phân loại theo 5-tuple |

```mermaid
graph TD
  R["1: htb root"] --> P["1:1 rate=ceil=20Mbit"]
  P --> C["1:10 control 1M prio 0"]
  P --> A["1:20 F1 7M prio 1"]
  P --> B["1:30 F2 7M prio 1"]
  P --> D["1:40 F3 2M prio 2"]
  P --> E["1:50 F4 2M prio 2"]
  P --> F["1:60 default 1M prio 3"]
```

Giá trị chuẩn: [qos_classes.csv](../../topology/qos_classes.csv). Tổng `rate` = 20M = C. `prio` chỉ quyết định thứ tự **mượn** phần dư.

### Phân loại

| Thứ tự filter | Khớp | Class |
|---|---|---|
| 1 | ARP | control |
| 2 | OSPF (89), PIM (103), IGMP (2), TCP **sport 179**, TCP **dport 179**, DSCP CS6 | control |
| 3 | UDP + src IP + dst IP + dst port của F1..F4 | class của flow |
| — | còn lại (ICMP, multicast TV, report) | default |

Flow filter **bắt buộc** có protocol và port: phiên iBGP R4–R6 dùng đúng cặp 10.2.255.4 ↔ 10.2.255.6 của F4, nếu chỉ lọc theo IP thì routing lọt vào class của F4. RIP chỉ chạy trên L01, L02, không qua bottleneck nào. Kiểm chứng bằng counter từng class (TC-QOS-09).

## 14.4 Cấu hình thí nghiệm

| | QOS-BASE (đối chứng) | QOS-HTB | QOS-HTB-FQ (optional) |
|---|---|---|---|
| Capacity (1:1) | 20M | 20M | 20M |
| Control class | 1M, pfifo 50 | như BASE | như BASE |
| Data | **một** class 19M, pfifo 200 | F1 50, F2 50, F3 40, F4 40, default 20 (pfifo) | cùng class, leaf fq_codel |
| Bảo đảm theo flow | không | có | có |
| Tổng queue data | 200 gói | 200 gói | theo tham số fq_codel, không quy đổi được chính xác |

BASE và HTB chỉ khác ở việc chia class data. Khác biệt không loại bỏ được: queue budget bị chia nhỏ theo class, nên một flow đơn lẻ có hàng đợi ngắn hơn so với FIFO chung. So sánh trực tiếp luôn dùng **cùng routing policy** (Q1: SC-P2; Q2: SC-P1), cùng offered load, packet size, điểm shape, thời lượng, warm-up, số lần lặp và background traffic.

## 14.5 Traffic profile

| Flow | Profile A (bảo vệ ứng dụng) | Profile B (kiểm tra phân bổ) | Class rate |
|---|---|---|---|
| F1 | 6 | 10 | 7 |
| F2 | 6 | 10 | 7 |
| F3 | 15 | 15 | 2 |
| F4 | 15 | 15 | 2 |
| Tổng offered | 42 | 50 | C = 20 |

Đơn vị Mbit/s, payload UDP 1470 B. Profile A trả lời "ứng dụng 6M có được bảo vệ không"; **không** chứng minh mức 7M. Profile B trả lời "mỗi flow có được ít nhất class rate khi đủ nhu cầu không".

### Overhead

HTB đếm cả header Ethernet: 1470 payload → 1512 B, hệ số ≈ 0.972 (`[PENDING]` xác nhận bằng counter). Vì vậy:

| Mức | Class rate (HTB) | Goodput tương đương |
|---|---|---|
| guarantee 7M | 7.00 | ≈ 6.81 |
| offered A 6M | ≈ 6.17 | 6.00 |

`[PENDING]` Đơn vị của `iperf -b` khác nhau giữa phiên bản; đọc tốc độ gửi thực từ sender.

Ở profile B phần dư (~2M từ control và default rảnh) được F1/F2 mượn trước, nên F1/F2 **có thể vượt** 7M. Tiêu chí là "không thấp hơn", không phải "đúng bằng".

## 14.6 Congestion, hiệu lực, kết luận

Ba câu hỏi tách riêng: (A) có congestion không; (B) congestion ảnh hưởng flow được bảo vệ thế nào; (C) QoS có hiệu lực không.

**A. Bằng chứng congestion** (đủ tất cả):

1. Offered tại bottleneck > C (tính từ tốc độ gửi thực, ≥ 1.3×C).
2. Throughput egress (byte counter) ≥ 0.9×C.
3. Drop tại class của shaper tăng; backlog > 0 ở các mẫu trong lúc đo.
4. Receiver tổng có loss.

**Điều kiện hợp lệ:** có A; E0 đạt ≥ 3×C; drop không phát sinh ở NIC hay qdisc khác; host CPU < 85%, guest softirq không bão hòa; neighbor OSPF/BGP/PIM không flap; đường đi đúng scenario.

| Kết luận | Khi nào |
|---|---|
| VALID EXPERIMENT | mọi điều kiện hợp lệ đạt |
| INVALID EXPERIMENT | thiếu một điều kiện; ghi lý do, giữ dữ liệu, chạy thêm |
| QOS PASS | run QOS-HTB hợp lệ và đạt ngưỡng ở **cả 5** lần |
| QOS FAIL | bất kỳ run HTB hợp lệ nào không đạt |
| INCONCLUSIVE | chưa đủ 5 run hợp lệ, hoặc BASE cũng đạt ngưỡng nên không thấy được tác dụng |

FIFO có thể tình cờ cho F1/F2 đủ băng thông dù đang congestion. Khi đó congestion **vẫn được xác nhận**; guarantee của HTB vẫn đánh giá PASS/FAIL, còn hiệu lực so sánh (C) là INCONCLUSIVE. Không chỉnh tham số giữa chừng hay bỏ run hợp lệ để có kết quả đẹp; muốn đổi profile thì đổi trong CSV và đo lại cả BASE lẫn HTB.

### Acceptance (đề xuất của nhóm, không phải rubric)

| Profile | Tiêu chí cho QOS-HTB, mỗi flow F1 và F2 |
|---|---|
| A | goodput ≥ 95% offered (≥ 5.70); loss ≤ 2% |
| B | class rate đo từ counter ≥ 6.65; goodput ≥ 6.47; tổng egress ≥ 0.9×C; loss được phép |

## 14.7 Quy trình

| Bước | Thí nghiệm |
|---|---|
| E0 | Không shaper, một flow: trần đường đi ≥ 3×C |
| E1 | Từng flow riêng với shaper |
| E2 | 4 flow, tổng offered < C: không mất |
| E3 | QOS-BASE quá tải (profile A, rồi B) |
| E4 | QOS-HTB quá tải (cùng profile) |
| E5 | Lặp E3/E4 trên đường peering (F4 không cạnh tranh) |
| E6 | F3/F4 bật/tắt giữa chừng: borrowing |
| E7 | QOS-HTB-FQ (optional) |

Warm-up 10 s, đo 60 s, 5 lần, báo median, min, max của **mọi** run hợp lệ. Start server trước, 4 client cách nhau < 1 s. Đo tại receiver (goodput, loss, jitter), `tc -s class show` trước/sau, mẫu backlog mỗi 5 s, CPU host và guest. UDP cho tiêu chí; TCP là phần phụ. Cân nhắc tắt GRO/GSO/TSO `[PENDING ethtool]`. Tắt VPN và multicast trong phép đo.

## Bảng kết quả (chưa đo)

| Run | Config | Profile | Flow | Offered | Goodput | Loss | Class rate | Verdict |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

## Lỗi thường gặp và kiến thức

| Lỗi | Dấu hiệu |
|---|---|
| Shape sai chiều/interface | counter = 0 |
| Filter không khớp | traffic vào default |
| Offload tạo gói siêu lớn | rate dao động |

Cần hiểu: shaping vs policing; guarantee vs priority; vì sao đối chứng phải cùng capacity và chỉ khác một biến.
