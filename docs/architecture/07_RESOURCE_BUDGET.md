# 07 — Resource budget

Mục tiêu: chạy 14 VM an toàn. Mọi số tính toán là **ESTIMATED**; ngưỡng là `[DESIGN DECISION]`, chưa benchmark.

## Giả định

Host 15.21 GiB; overhead VirtualBox 150 MiB/VM (2.05 GiB); Windows reserve 4 GiB; 1 vCPU/VM, tức 14 vCPU trên 12 logical (1.17:1) và 6 core (2.33:1).

## Kịch bản RAM

| | A: 14×512 | B: 4×512 + 5×384 + 4×256 + 1×384 | C (đề xuất) |
|---|---:|---:|---:|
| Assigned | 7.00 GiB | 5.25 GiB | 7.00 GiB |
| Overhead | 2.05 | 2.05 | 2.05 |
| Windows | 4.00 | 4.00 | 4.00 |
| Còn lại | 2.16 | 3.91 | 2.16 |
| Rủi ro | Phải đóng browser/IDE nặng | Cao: từng ghi nhận 384 MiB không đủ boot EFI | Vừa |

**C = 512 MiB cho tất cả**, rồi mới giảm: sau TC-RES-01, nếu PC idle và boot ổn ở 384 MiB thì hạ PC (tiết kiệm 0.5 GiB). Không giảm khi chưa đo. Border router không giảm.

## VBS

VirtualBox chạy trên Hyper-V backend; hiệu năng CPU/network có thể thấp và dao động. Không đề xuất tắt VBS. Đối phó: shaper đặt thấp (20 Mbps), đo headroom trước ([14](../protocols/14_QOS_DESIGN.md)), lặp 5 lần.

## Disk và placement

| Phương án | Ban đầu | Tăng tối đa mỗi clone (giữ 5 GiB) | Nhận xét |
|---|---|---|---|
| Linked trên D, parent là VM lab cũ | ~2 GiB | ~0.96 GiB | Đụng lab cũ: loại |
| Golden + 14 linked trên D | ~6.6 GiB | ~0.63 GiB | Chạy được, chật |
| 2 golden (router, host) + 14 linked trên D | ~11.2 GiB | ~0.30 GiB | Loại |
| **Golden + 14 linked trên C** | ~6.6 GiB | ~2 GiB | **Đề xuất, cần bạn đồng ý** |

Project Git ở D trong mọi phương án. Một golden chung cho router và host (FRR cài sẵn, daemon tắt trên host): ít disk, một chỗ để sửa. Tách base chỉ khi golden quá nặng cho PC.

## Tăng trưởng

| Nguồn | Mức | Đối phó |
|---|---|---|
| Boot + lab | 57–75 MiB/VM (quan sát) | chấp nhận |
| apt update/upgrade | có thể ~1 GiB | tắt auto update, cài trong golden |
| Log FRR debug, pcap | không giới hạn | không bật debug lâu dài; capture có `-c` |
| Saved state | tới ~7 GiB | cấm save state, chỉ ACPI shutdown |
| Snapshot | thêm một cấp diff | chỉ 1 snapshot trên golden |

Linked clone phụ thuộc parent disk: xóa hoặc dời golden là hỏng cả 14 VM.

## Guardrails `[DESIGN DECISION]`

| Ngưỡng | Giá trị |
|---|---|
| Disk trống tối thiểu trên ổ chứa clone để provision/start | 8 GiB |
| Cảnh báo / dừng | 6 GiB / 5 GiB |
| RAM trống trước full startup | ≥ assigned + overhead + 1.5 GiB = **10.6 GiB** (ước lượng; tính lại sau TC-RES-01) |
| RAM trống khi đang chạy | ≥ 1.5 GiB |

## Startup, chế độ, shutdown

Nguồn chuẩn của profile: [resource_profiles.csv](../../topology/resource_profiles.csv).

Thứ tự start (mỗi đợt tối đa 3, chờ SSH sẵn sàng): R5, R4, R6 → R2, R7 → R1, R3, R8 → R9, TV → PC1–PC4.

| Profile | VM | RAM assigned |
|---|---|---:|
| `igp` | R1–R3, PC1, PC2 | 2.5 GiB |
| `bgp` | 9 router | 4.5 GiB |
| `multicast` | 9 router, TV, 4 PC (TC-MC-02/03 cần đủ receiver) | 7.0 GiB |
| `full` | 14 | 7.0 GiB |

Shutdown: PC, TV → router biên ngoài → Tier 1; ACPI, chờ `poweroff`, không force tự động.

## Lỗi thường gặp và kiểm chứng

VM bị kill/treo do thiếu RAM; boot chậm khi start đồng loạt. Kiểm chứng: TC-RES-01, TC-RES-02.
