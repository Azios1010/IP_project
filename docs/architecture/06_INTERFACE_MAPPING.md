# 06 — Interface mapping

**Nguồn chuẩn duy nhất cho NIC mapping.** Bản máy đọc: [interfaces.csv](../../topology/interfaces.csv).

## Bốn khái niệm cần tách

| Khái niệm | Ví dụ | Ai quyết định |
|---|---|---|
| VBox NIC slot | 1..5 | Provisioner |
| MAC address | sinh lúc provision, không lưu sẵn trong repo | Provisioner |
| Linux/guest interface name | đặt bằng netplan `set-name` theo MAC | Guest config |
| Internal Network name | ipn-L01 | links.csv |

## Cơ chế map `[DESIGN DECISION]`

1. Provisioner đặt MAC locally-administered, xác định được (deterministic): `02` + 3 byte hash của `lab-id` + 1 byte chỉ số thiết bị + 1 byte slot; kiểm tra không trùng với VM đã đăng ký.
2. Config renderer tạo netplan `match: {macaddress}` + `set-name: <if_name>`.
3. Không tài liệu hay script nào giả định `eth0`, `enp0s3`.

`[PENDING VERIFICATION]` `set-name` theo MAC trên netplan/networkd của guest; tên interface ≤ 15 ký tự (mọi tên dưới đây thỏa).

## Bảng mapping

Cột Logical interface = Guest interface sau khi đổi tên.

| VM | Slot | Logical interface | Guest interface | Network mode | Internal Network | Connected to | IP reference | Purpose |
|---|---|---|---|---|---|---|---|---|
| R1 | 1 | mgmt0 | mgmt0 | hostonly | - | Windows host | 05: R1/mgmt0 | quản trị |
| R1 | 2 | to-r2 | to-r2 | intnet | ipn-L01 | R2 | 05: R1/to-r2 | ISP1 core |
| R1 | 3 | lan0 | lan0 | intnet | ipn-L10 | PC1 | 05: R1/lan0 | Home/Office 1 |
| R2 | 1 | mgmt0 | mgmt0 | hostonly | - | Windows host | 05: R2/mgmt0 | quản trị |
| R2 | 2 | to-r1 | to-r1 | intnet | ipn-L01 | R1 | 05: R2/to-r1 | ISP1 core |
| R2 | 3 | to-r3 | to-r3 | intnet | ipn-L02 | R3 | 05: R2/to-r3 | ISP1 core |
| R2 | 4 | to-r4 | to-r4 | intnet | ipn-L03 | R4 | 05: R2/to-r4 | ISP1 - Tier 1 |
| R2 | 5 | to-r7 | to-r7 | intnet | ipn-L04 | R7 | 05: R2/to-r7 | Direct peering (bật/tắt) |
| R3 | 1 | mgmt0 | mgmt0 | hostonly | - | Windows host | 05: R3/mgmt0 | quản trị |
| R3 | 2 | to-r2 | to-r2 | intnet | ipn-L02 | R2 | 05: R3/to-r2 | ISP1 core |
| R3 | 3 | lan0 | lan0 | intnet | ipn-L11 | PC2 | 05: R3/lan0 | Home/Office 2 |
| R4 | 1 | mgmt0 | mgmt0 | hostonly | - | Windows host | 05: R4/mgmt0 | quản trị |
| R4 | 2 | to-r2 | to-r2 | intnet | ipn-L03 | R2 | 05: R4/to-r2 | ISP1 - Tier 1 |
| R4 | 3 | to-r5 | to-r5 | intnet | ipn-L05 | R5 | 05: R4/to-r5 | Tier 1 core |
| R4 | 4 | tv0 | tv0 | intnet | ipn-L15 | TV | 05: R4/tv0 | TV vị trí thay thế (OPTIONAL) |
| R5 | 1 | mgmt0 | mgmt0 | hostonly | - | Windows host | 05: R5/mgmt0 | quản trị |
| R5 | 2 | to-r4 | to-r4 | intnet | ipn-L05 | R4 | 05: R5/to-r4 | Tier 1 core |
| R5 | 3 | to-r6 | to-r6 | intnet | ipn-L06 | R6 | 05: R5/to-r6 | Tier 1 core |
| R5 | 4 | tv0 | tv0 | intnet | ipn-L14 | TV | 05: R5/tv0 | TV mặc định |
| R6 | 1 | mgmt0 | mgmt0 | hostonly | - | Windows host | 05: R6/mgmt0 | quản trị |
| R6 | 2 | to-r5 | to-r5 | intnet | ipn-L06 | R5 | 05: R6/to-r5 | Tier 1 core |
| R6 | 3 | to-r7 | to-r7 | intnet | ipn-L07 | R7 | 05: R6/to-r7 | Tier 1 - ISP2 |
| R6 | 4 | tv0 | tv0 | intnet | ipn-L16 | TV | 05: R6/tv0 | TV vị trí thay thế (OPTIONAL) |
| R7 | 1 | mgmt0 | mgmt0 | hostonly | - | Windows host | 05: R7/mgmt0 | quản trị |
| R7 | 2 | to-r6 | to-r6 | intnet | ipn-L07 | R6 | 05: R7/to-r6 | Tier 1 - ISP2 |
| R7 | 3 | to-r8 | to-r8 | intnet | ipn-L08 | R8 | 05: R7/to-r8 | ISP2 core |
| R7 | 4 | to-r9 | to-r9 | intnet | ipn-L09 | R9 | 05: R7/to-r9 | ISP2 core |
| R7 | 5 | to-r2 | to-r2 | intnet | ipn-L04 | R2 | 05: R7/to-r2 | Direct peering (bật/tắt) |
| R8 | 1 | mgmt0 | mgmt0 | hostonly | - | Windows host | 05: R8/mgmt0 | quản trị |
| R8 | 2 | to-r7 | to-r7 | intnet | ipn-L08 | R7 | 05: R8/to-r7 | ISP2 core |
| R8 | 3 | lan0 | lan0 | intnet | ipn-L12 | PC3 | 05: R8/lan0 | Home/Office 3 |
| R9 | 1 | mgmt0 | mgmt0 | hostonly | - | Windows host | 05: R9/mgmt0 | quản trị |
| R9 | 2 | to-r7 | to-r7 | intnet | ipn-L09 | R7 | 05: R9/to-r7 | ISP2 core |
| R9 | 3 | lan0 | lan0 | intnet | ipn-L13 | PC4 | 05: R9/lan0 | Home/Office 4 |
| PC1 | 1 | mgmt0 | mgmt0 | hostonly | - | Windows host | 05: PC1/mgmt0 | quản trị |
| PC1 | 2 | data0 | data0 | intnet | ipn-L10 | R1 | 05: PC1/data0 | Home/Office 1 |
| PC2 | 1 | mgmt0 | mgmt0 | hostonly | - | Windows host | 05: PC2/mgmt0 | quản trị |
| PC2 | 2 | data0 | data0 | intnet | ipn-L11 | R3 | 05: PC2/data0 | Home/Office 2 |
| PC3 | 1 | mgmt0 | mgmt0 | hostonly | - | Windows host | 05: PC3/mgmt0 | quản trị |
| PC3 | 2 | data0 | data0 | intnet | ipn-L12 | R8 | 05: PC3/data0 | Home/Office 3 |
| PC4 | 1 | mgmt0 | mgmt0 | hostonly | - | Windows host | 05: PC4/mgmt0 | quản trị |
| PC4 | 2 | data0 | data0 | intnet | ipn-L13 | R9 | 05: PC4/data0 | Home/Office 4 |
| TV | 1 | mgmt0 | mgmt0 | hostonly | - | Windows host | 05: TV/mgmt0 | quản trị |
| TV | 2 | data0 | data0 | intnet | ipn-L14 | R5 | 05: TV/data0 | TV mặc định |

TV dùng một data NIC (slot 2, logical `data0`), đổi Internal Network giữa ipn-L14/L15/L16 khi dời nguồn theo [tv_profiles.csv](../../topology/tv_profiles.csv); bảng trên là baseline. R4, R6 có sẵn NIC `tv0` từ lúc provision.

## Số lượng NIC

| Thiết bị | Data | + mgmt | Ghi chú |
|---|---|---|---|
| R2, R7 | 4 | **5** | Vượt 4 tab của VirtualBox GUI |
| R4, R5, R6 | 3 | 4 | gồm tv0 |
| R1, R3, R8, R9 | 2 | 3 | |
| PC, TV | 1 | 2 | |

Ba mức khác nhau: (1) **khả năng VirtualBox công bố**: tài liệu 7.2 cho cấu hình tối đa 8 adapter qua `VBoxManage` (theo review, chưa mở lại tài liệu); GUI chỉ hiện 4 tab không phải giới hạn; (2) **guest tương thích**: chưa biết; (3) **đã chạy thật**: chưa. `[PENDING RUNTIME VERIFICATION]` Phải thử ở Phase 2 (TC-ENV-04) trước khi provision hàng loạt.

Phương án thay thế, theo thứ tự, **không bỏ link nào**:

1. Đổi chipset sang ICH9 (nhiều adapter hơn) cho R2, R7.
2. R2, R7 không có mgmt NIC: SSH qua jump host R1/R8 theo địa chỉ data, serial/console làm đường khẩn cấp.
3. Gộp hai link nội AS bằng VLAN trên một NIC (đổi mapping, giữ logical topology). Chỉ dùng khi 1 và 2 thất bại.

NIC type: virtio-net để giảm CPU `[DESIGN DECISION, pending kiểm tra driver]`; dự phòng 82540EM (đã từng dùng).

## Lỗi thường gặp

Clone giữ MAC cũ; netplan không match vì MAC viết khác định dạng; NIC 5 không xuất hiện trong guest. Kiểm tra: `ip -br link` so với bảng MAC do provisioner xuất ra (file local, không commit).
