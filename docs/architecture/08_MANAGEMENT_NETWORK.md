# 08 — Management network

Mục tiêu: điều khiển 14 VM từ Windows, offline, không làm sai thí nghiệm. Phạm vi thiết kế; chưa thay đổi gì.

## So sánh

| Tiêu chí | Host-only | NAT port forwarding | GuestControl |
|---|---|---|---|
| Offline | Có | Có | Có |
| Guest có Internet khi host online | **Không** | Có (rủi ro auto-upgrade) | tùy NIC |
| Cô lập L2 giữa VM | Không, cần firewall | Có | Có |
| Cần thêm trong guest | SSH | SSH | Guest Additions (chưa có) |
| Địa chỉ | IP riêng mỗi VM | 127.0.0.1:port | — |

**Chọn host-only** `[DESIGN DECISION]`: không thể ra Internet ngoài ý muốn, địa chỉ dễ nhớ. Dùng adapter host-only mặc định 192.168.56.0/24 (không phải sửa cấu hình global nếu adapter đã có). Dự phòng: NAT forwarding.

## Địa chỉ

Host .1; R1–R9 .11–.19; PC1–PC4 .21–.24; TV .31; DHCP của VirtualBox (.101–.254) chỉ dùng lúc bootstrap. Bảng chuẩn: [05](05_IP_ADDRESSING_PLAN.md).

## Cô lập `[DESIGN DECISION]`

1. mgmt0 không có gateway, không default route, không DNS.
2. Không đưa mgmt0 vào RIP/OSPF/BGP/PIM; không `redistribute connected`.
3. Firewall guest trên mgmt0: chỉ cho TCP/22 từ 192.168.56.1 và trả lời; drop còn lại, **không forward vào/ra mgmt0**.
4. Ứng dụng multicast phải bind đúng data interface.
5. iperf bind địa chỉ data (`-B`), nên management traffic không lẫn vào phép đo; QoS đặt trên interface data.

Lý do mục 3: host-only là một L2 chung, nếu không lọc thì PC có đường tắt và multicast có thể "chạy được" qua mgmt, cho kết quả giả.

## Bootstrap: phá vòng phụ thuộc

Vấn đề: clone có MAC mới; netplan cuối cùng match theo MAC được đẩy qua SSH; SSH lại cần mạng. Vì vậy có **ba cấu hình mạng tách biệt**:

| Cấu hình | Khi nào | Nội dung |
|---|---|---|
| Bootstrap | nằm sẵn trong golden | match **mọi** ethernet theo name glob `e*`, DHCP, `dhcp-identifier: mac`, `use-routes: false`, `use-dns: false`, `optional: true` |
| Final management | stage 5–6 | match MAC, `set-name`, IP tĩnh, không gateway |
| Final data plane | stage 7 | địa chỉ data theo [05](05_IP_ADDRESSING_PLAN.md) |

### Phương án

| Phương án | Đánh giá |
|---|---|
| **DHCP bootstrap, chỉ cắm cable NIC 1** | **Chính.** Không cần biết tên hay MAC trong guest; NIC data không có carrier nên không DHCP; Internal Network cũng không có DHCP server |
| Khởi tạo tay ở console | **Fallback.** Chắc chắn chạy, chậm (14 máy) |
| GuestControl | Chỉ khi audit thấy Guest Additions; không cài thêm chỉ để bootstrap |

### Các stage

| Stage | Việc | Điều kiện qua |
|---|---|---|
| 0 Golden | profile bootstrap; host key bị xóa và sinh lại ở boot đầu; `/etc/machine-id` rỗng; tắt auto-update, cloud-init; account lab | image không có key của ai |
| 0b Cá nhân hóa (mỗi laptop) | boot golden đã import, console: thêm **public key** của mình vào `authorized_keys`, tắt password SSH, **niêm phong lại** (rỗng machine-id, xóa host key), shutdown, snapshot `golden-local` | snapshot không mang identity đã sinh |
| 1 Identity | clone; MAC deterministic; NIC 1 cable on, NIC 2..N off | MAC không trùng |
| 2 Kết nối đầu | boot **từng máy một** | guest xin DHCP |
| 3 Discovery | `VBoxManage dhcpserver findlease` theo MAC của NIC 1 | có lease; hết hạn thời gian thì console |
| 4 Trust | SSH bằng key; ghi host key mới vào `.local/known_hosts` (xóa entry cũ khi tạo lại máy); xác minh `ip -br link` chứa đúng các MAC đã gán | đúng guest |
| 5 Cấu hình | đặt hostname; ghi netplan cuối: match MAC + `set-name`, mgmt0 có **cả DHCP và IP tĩnh**; xóa file bootstrap; reboot (đổi tên interface) | — |
| 6 Xác minh tĩnh | SSH vào IP tĩnh, rồi mới bỏ DHCP trên mgmt0 và apply; bật firewall mgmt0; cắm cable NIC 2..N | SSH qua IP tĩnh, không default route |
| 7 Data plane | `ipnet deploy` | TC-IP |

```mermaid
sequenceDiagram
  participant H as Host
  participant C as Clone
  H->>C: boot (chỉ NIC 1 cắm cable)
  C->>H: DHCP (profile bootstrap)
  H->>H: findlease theo MAC
  H->>C: SSH bằng key, kiểm tra MAC
  H->>C: netplan cuối (DHCP + static), reboot
  H->>C: SSH vào IP tĩnh
  H->>C: bỏ DHCP, firewall, cắm cable data
```

**Giữ kết nối khi chuyển DHCP → static:** bước 5 giữ DHCP song song, nên nếu IP tĩnh sai vẫn vào được bằng lease. **Recovery khi mất SSH:** console → khôi phục netplan bootstrap; hoặc xóa clone đó (của project) và tạo lại, sau khi người dùng đồng ý.

`[PENDING RUNTIME VERIFICATION]` TC-BOOT-01..04 phải PASS trên **một VM thử** trước khi provision 14 máy. Precondition: DHCP server của host-only adapter bật; nếu chưa, bật nó là thay đổi cấu hình VirtualBox và cần người dùng cho phép (OQ-19).

## Rủi ro identity

| Rủi ro | Xử lý |
|---|---|
| Trùng host key, machine-id | stage 0 và 0b |
| Trùng MAC | stage 1 |
| Default route qua mgmt | `use-routes: false`; không NAT |
| Auto-update | mask apt-daily(.upgrade).timer, unattended-upgrades; tắt snap refresh, motd-news |
| Leak subnet mgmt | TC-MGMT-02 |

## Authentication và credential

- Mỗi người tự tạo cặp ed25519; private key ở thư mục người dùng, **không** trong repo và không trong golden.
- Account lab có mật khẩu riêng cho lab (chỉ dùng console, trao đổi ngoài Git); sudo NOPASSWD cho account automation trong lab cô lập (trade-off chấp nhận vì VM không có Internet).
- Xác minh host key lần đầu là trust-on-first-use trên mạng host-only, từng máy một; muốn chặt hơn thì so fingerprint ở console.

## Verification và lỗi thường gặp

TC-BOOT-01..04, TC-MGMT-01..03. Lỗi: DHCP server tắt; name glob không khớp; firewall khóa SSH (cứu bằng console).
