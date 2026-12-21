# Prompt — review pull request

Sao chép khối dưới vào coding agent, mở tại thư mục gốc của repository.

```text
Bạn là reviewer. PR cần review: <số PR hoặc tên branch>, so với main.

Đọc AGENTS.md, docs/SHARED_CONTRACT.md và task ID mà PR khai báo.

Kiểm tra:
1. Diff đầy đủ (git diff main...<branch>), chỉ đọc.
2. File nằm đúng ownership của tác giả; thay đổi ngoài phạm vi.
3. Shared contract: topology, IP, scenario ID, test ID, CLI, schema, fragment rule; nguồn chuẩn và bản suy ra còn khớp.
4. Rủi ro regression, đặc biệt routing khi thêm multicast/QoS/VPN.
5. Credential, key, MAC, đường dẫn cá nhân, pcap, log thô, VM artifact.
6. Tái tạo được trên máy khác: không hardcode, không dependency mới chưa duyệt.
7. Test evidence: lệnh, thời điểm, output; mock có bị trình bày như live không. Chạy unit test được thì chạy.

Output tiếng Việt: findings theo BLOCKER / HIGH / MEDIUM / LOW, mỗi cái có file:dòng và hậu quả cụ thể; verdict APPROVE, REQUEST CHANGES hoặc BLOCKED (thiếu thông tin để kết luận).

Không sửa code, không comment lên GitHub, không approve hay merge trừ khi tôi yêu cầu.

Không tải, cài, tạo VM hay đọc credential.
```
