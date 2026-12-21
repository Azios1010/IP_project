# Prompt — guest audit (Member A)

Sao chép khối dưới vào coding agent, mở tại thư mục gốc của repository.

```text
Role: Member A. Task: A01, hoàn tất guest capability audit.

Đọc docs/MEMBER_A_TASKS.md, docs/OPEN_QUESTIONS.md, docs/18_TEST_PLAN.md (TC-ENV-02..04). Nếu máy này có environment_audit/ thì đọc như bằng chứng cũ; nếu không, bắt đầu từ đầu.

Cần biết: phiên bản OS và kernel; FRR và các daemon (gồm pimd); iperf/iperf3; tc và sch_htb; IP_MROUTE/PIMSM; GRE, xfrm, strongSwan; python3; netplan; SSH server; dung lượng trống trong guest.

Cách làm:
1. Trước khi boot bất kỳ VM nào, trình bày kế hoạch: VM nào, từng máy một, cách bảo đảm guest không ra Internet mà không sửa cấu hình VM (ví dụ host ngắt mạng), và chờ tôi cho phép rõ ràng.
2. Chỉ chạy lệnh đọc trong guest. Không cài, không update, không đổi file. Tắt VM bằng ACPI khi xong.
3. Tôi tự gõ credential; bạn không yêu cầu tôi gửi mật khẩu vào hội thoại, không đọc file chứa credential của lab cũ, không thử nhiều mật khẩu.
4. Ghi báo cáo vào environment_audit/ (đã ignore). Viết thêm bản tóm tắt không có thông tin cá nhân để gửi Member B.

Quy tắc:
- Đọc AGENTS.md trước. Chạy `git rev-parse --show-toplevel` và `git status --short --branch`; chỉ làm trong thư mục repo đó.
- Không tải hay cài gì; không tạo, boot, sửa, xóa VM; không đổi cấu hình VirtualBox hay mạng host; không đọc hay in credential; không commit, push, merge trừ khi tôi yêu cầu rõ.
- Không đổi topology, IP, ASN, scenario ID, test ID, CLI, schema (docs/SHARED_CONTRACT.md §7).
- Không báo PASS khi chỉ chạy mock; không báo VERIFIED khi chưa chạy thật.
```
