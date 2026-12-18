# 03 — System architecture

Mục tiêu: các lớp của hệ thống và ranh giới giữa chúng. Phạm vi: một laptop, offline.

## Overall

```mermaid
graph TB
  subgraph Host["Windows host"]
    CLI["Automation CLI (PLANNED, Python)"]
    DATA["topology/*.csv + configs/templates"]
    VBM["VBoxManage"]
    SSH["SSH client (Paramiko/OpenSSH)"]
    RES["results/ (evidence)"]
  end
  subgraph VBox["VirtualBox"]
    MG["host-only: management"]
    IN["Internal Networks ipn-L01..L16"]
    VM["14 VM Ubuntu + FRR"]
  end
  DATA --> CLI
  CLI --> VBM --> VM
  CLI --> SSH --> MG --> VM
  VM --- IN
  SSH --> RES
```

## Các lớp

| Lớp | Thành phần | Vấn đề giải quyết |
|---|---|---|
| Virtualization | VirtualBox, linked clone | 14 máy trên một laptop, tiết kiệm disk |
| Guest OS | Ubuntu 20.04 `[ASSUMPTION]` | Kernel forwarding, multicast routing, tc |
| Routing software | FRR (zebra, ripd, ospfd, bgpd, pimd) `[PENDING]` | Một công cụ cho mọi giao thức |
| Management plane | mgmt0 host-only, SSH | Điều khiển mà không đụng routing lab |
| Control plane | RIP, OSPF, BGP, PIM, IGMP | Tính đường |
| Data plane | Linux FIB, MFC, qdisc | Chuyển gói, xếp hàng |
| Automation | CLI Windows | Lặp lại được, idempotent |
| Testing | test runner qua SSH | Kết quả có cấu trúc |
| Evidence | `results/raw/`, `results/sanitized/`, `results/summary/` | Chứng minh khi bảo vệ |

Vì sao FRR thay vì tự viết static route: đề yêu cầu routing protocol; FRR có cả `pimd`. Phương án khác: Quagga (cũ, pimd kém), BIRD (không có PIM). Trade-off: phải cài package.

## Logical network

```mermaid
graph LR
  ISP1["AS65010 (RIP)"] ---|eBGP| T1["AS65000 (OSPF + iBGP mesh)"]
  T1 ---|eBGP| ISP2["AS65020 (OSPF)"]
  ISP1 -.->|eBGP peering, optional| ISP2
```

## Phân biệt khái niệm

| Khái niệm | Nghĩa | Ví dụ |
|---|---|---|
| Physical topology | Dây (Internal Network) | L03 nối R2–R4 |
| Logical topology | AS, area, subnet | R4–R6 là iBGP neighbor dù không nối trực tiếp |
| Routing adjacency | Phiên giao thức | OSPF R4–R5; BGP R2–R7 |
| Forwarding path | Đường gói theo FIB | PC1→PC3 có thể qua L04 hoặc Tier 1 |
| Management connectivity | Mạng quản trị | 192.168.56.0/24, ngoài mọi routing |

## Automation workflow

```mermaid
graph LR
  D[doctor] --> V[validate] --> P[provision] --> S[start] --> B[bootstrap] --> DP[deploy] --> ST[status] --> T[test] --> C[collect] --> SP[stop]
```

## Configuration deployment workflow

```mermaid
sequenceDiagram
  participant C as CLI
  participant G as Guest
  C->>C: đọc CSV, render template
  C->>C: validate (IP, link, policy)
  C->>G: đọc cấu hình hiện tại, so diff
  alt có thay đổi
    C->>G: backup, ghi file, reload FRR/netplan
    C->>G: kiểm tra interface/neighbor
    G-->>C: lỗi thì khôi phục backup
  else không đổi
    C-->>C: skip
  end
```

## Testing workflow

```mermaid
graph TD
  A[chọn scenario] --> B[áp dụng policy/link]
  B --> C[chờ convergence có timeout]
  C --> D[chạy test]
  D --> E[ghi raw local, tạo bản sanitized]
  E --> F{PASS?}
  F -- không --> G[thu thêm state để chẩn đoán]
  F -- có --> H[reset về scenario mặc định]
```

## Failure modes, verification, kiến thức bảo vệ

| Lỗi | Phát hiện |
|---|---|
| Management route leak vào data plane | TC-MGMT-02 |
| Forwarding tắt trên router | `ip_forward=0` trong `status` |
| Host CPU nghẽn làm sai QoS | resource monitor, TC-QOS-01 |

Kiểm chứng: mỗi lớp có nhóm test riêng ở [18](../18_TEST_PLAN.md). Cần giải thích được: control plane so với data plane, và vì sao management tách riêng.
