# 04 — Network topology

Mục tiêu: mô tả thiết bị, link và các scenario topology. Phạm vi: physical/logical topology; địa chỉ ở [05](05_IP_ADDRESSING_PLAN.md), NIC ở [06](06_INTERFACE_MAPPING.md). Bảng dưới được sinh cùng [devices.csv](../../topology/devices.csv) và [links.csv](../../topology/links.csv).

## Autonomous System

| AS | ASN (private) | Router | IGP | Aggregate quảng bá |
|---|---|---|---|---|
| ISP1 | 65010 | R1, R2, R3 | RIPv2 | 10.1.0.0/16 |
| Tier 1 | 65000 | R4, R5, R6 | OSPF | 10.2.0.0/16 |
| ISP2 | 65020 | R7, R8, R9 | OSPF | 10.3.0.0/16 |

## Thiết bị

| Device | Role | AS | IGP | BGP role | Interfaces | Purpose |
|---|---|---|---|---|---|---|
| R1 | access router | ISP1 | RIPv2 | - | to-r2, lan0 | Gateway LAN PC1 |
| R2 | border router | ISP1 | RIPv2 | eBGP x2 | to-r1, to-r3, to-r4, to-r7 | Biên duy nhất của ISP1; transit + peering |
| R3 | access router | ISP1 | RIPv2 | - | to-r2, lan0 | Gateway LAN PC2 |
| R4 | border router | T1 | OSPF | eBGP + iBGP | to-r2, to-r5, tv0 | Biên Tier 1 phía ISP1; bottleneck QoS Q1 |
| R5 | core router | T1 | OSPF | iBGP | to-r4, to-r6, tv0 | Transit nội bộ, RP, gắn TV mặc định |
| R6 | border router | T1 | OSPF | eBGP + iBGP | to-r5, to-r7, tv0 | Biên Tier 1 phía ISP2 |
| R7 | border router | ISP2 | OSPF | eBGP x2 | to-r6, to-r8, to-r9, to-r2 | Biên duy nhất của ISP2; transit + peering |
| R8 | access router | ISP2 | OSPF | - | to-r7, lan0 | Gateway LAN PC3 |
| R9 | access router | ISP2 | OSPF | - | to-r7, lan0 | Gateway LAN PC4 |
| PC1 | host | ISP1 | - | - | data0 | Receiver; nguồn F1 |
| PC2 | host | ISP1 | - | - | data0 | Receiver; nguồn F2 |
| PC3 | host | ISP2 | - | - | data0 | Receiver; đích F1 |
| PC4 | host | ISP2 | - | - | data0 | Receiver; đích F2 |
| TV | server | T1 | - | - | data0 | Internet TV source |

## Link

| Link ID | Endpoint A | Endpoint B | Type | Purpose |
|---|---|---|---|---|
| L01 | R1 | R2 | intra-AS | ISP1 core |
| L02 | R2 | R3 | intra-AS | ISP1 core |
| L03 | R2 | R4 | inter-AS | ISP1 - Tier 1 |
| L04 | R2 | R7 | peering | Direct peering (bật/tắt) |
| L05 | R4 | R5 | intra-AS | Tier 1 core |
| L06 | R5 | R6 | intra-AS | Tier 1 core |
| L07 | R6 | R7 | inter-AS | Tier 1 - ISP2 |
| L08 | R7 | R8 | intra-AS | ISP2 core |
| L09 | R7 | R9 | intra-AS | ISP2 core |
| L10 | R1 | PC1 | lan | Home/Office 1 |
| L11 | R3 | PC2 | lan | Home/Office 2 |
| L12 | R8 | PC3 | lan | Home/Office 3 |
| L13 | R9 | PC4 | lan | Home/Office 4 |
| L14 | R5 | TV | server-lan | TV mặc định |
| L15 | R4 | TV | server-lan-alt | TV vị trí thay thế (OPTIONAL) |
| L16 | R6 | TV | server-lan-alt | TV vị trí thay thế (OPTIONAL) |

Kiểm đếm: 9 link router–router (L01–L09), 4 link PC (L10–L13), 1 link TV mặc định (L14) = 14 link, 28 endpoint. L15, L16 không phải link dư giữa router: đó là hai LAN dự phòng để **dời vị trí** TV ([tv_profiles.csv](../../topology/tv_profiles.csv)); TV chỉ có một data NIC nên tại một thời điểm chỉ nằm ở một trong L14/L15/L16.

## Scenario

### A. Baseline, không peering (SC-P0)
```mermaid
graph LR
  subgraph ISP1["ISP1 - AS65010 - RIPv2"]
    PC1 --- R1 --- R2 --- R3 --- PC2
  end
  subgraph T1["Tier 1 - AS65000 - OSPF"]
    R4 --- R5 --- R6
    R5 --- TV
  end
  subgraph ISP2["ISP2 - AS65020 - OSPF"]
    PC3 --- R8 --- R7 --- R9 --- PC4
  end
  R2 ---|L03| R4
  R6 ---|L07| R7
```

### B. Bật direct peering (L04)
```mermaid
graph LR
  subgraph ISP1["ISP1 - AS65010 - RIPv2"]
    PC1 --- R1 --- R2 --- R3 --- PC2
  end
  subgraph T1["Tier 1 - AS65000 - OSPF"]
    R4 --- R5 --- R6
    R5 --- TV
  end
  subgraph ISP2["ISP2 - AS65020 - OSPF"]
    PC3 --- R8 --- R7 --- R9 --- PC4
  end
  R2 ---|L03| R4
  R6 ---|L07| R7
  R2 ===|L04| R7
```

### C. Ưu tiên peering (SC-P1)
```mermaid
graph LR
  PC1 ==> R1 ==> R2
  R2 ==>|L04 LP200| R7 ==> R8 ==> PC3
  R2 -.->|L03 dự phòng| R4 -.-> R5 -.-> R6 -.-> R7
```

### D. Ưu tiên Tier 1 (SC-P2)
```mermaid
graph LR
  PC1 ==> R1 ==> R2
  R2 ==>|L03 LP100| R4 ==> R5 ==> R6 ==> R7 ==> R8 ==> PC3
  R2 -.->|L04 LP50| R7
```

### E. Lỗi peering và fallback (SC-P3)

```mermaid
sequenceDiagram
  participant R2
  participant R7
  participant R4
  R2--xR7: L04 lỗi
  Note over R2,R7: hold timer 9s hết hạn, xóa route học từ peer
  R2->>R4: chọn route 10.3.0.0/16 qua Tier 1
  Note over R2,R7: L04 khôi phục, session Established, LP200 thắng lại
```

### F. Phân phối multicast (TV tại R5, RP = R5)
```mermaid
graph LR
  TV ==> R5
  R5 ==> R4 ==> R2
  R2 ==> R1 ==> PC1
  R2 ==> R3 ==> PC2
  R5 ==> R6 ==> R7
  R7 ==> R8 ==> PC3
  R7 ==> R9 ==> PC4
```

Cây multicast theo RPF về TV/RP (đều thuộc 10.2.0.0/16) nên **không đi qua L04**, kể cả khi unicast giữa hai ISP đi peering.

### G. Thí nghiệm QoS Q1 (đường Tier 1)
```mermaid
graph LR
  R1 -->|F1| R2
  R3 -->|F2| R2
  R2 -->|F1 F2 F3| R4
  R4 ==>|F1 F2 F3 F4 - bottleneck| R5
  R5 -->|F1 F2 F3 F4| R6
  R6 -->|F1 F2 F3| R7
  R7 -->|F1| R8 --> PC3
  R7 -->|F2| R9 --> PC4
```

## Common failure modes và kiểm chứng

| Lỗi | Dấu hiệu | Kiểm tra |
|---|---|---|
| Gõ sai tên Internal Network | Hai đầu "UP" nhưng không ARP được | So NIC thực tế với interfaces.csv; TC-TOP-02 |
| Nối nhầm slot | IP đúng, neighbor sai | Đối chiếu MAC ↔ slot (06) |
| TV ở sai LAN | Source không tới RP | `scenario_id` hiện hành, TC-TOP-03 |

Cần hiểu để bảo vệ: physical link khác routing adjacency (L03, L04, L07 không có IGP adjacency nhưng có eBGP); đường đi của gói do FIB quyết định, không do hình vẽ.
