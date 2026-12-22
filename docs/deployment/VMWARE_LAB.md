# Dựng topology và cấu hình SSH trên VMware

Lab VMware dùng cùng dữ liệu [topology](../../topology) với thiết kế của nhóm. Tệp VMX, đĩa VM, khóa riêng và log chạy máy nằm ở môi trường local. Bạn có thể dùng mã trong repo để cấu hình lại 14 VM lab trên laptop khác.

## Chuẩn bị 14 VM

Tạo hoặc mở 14 VM lab Ubuntu Server trong VMware Workstation. Chuẩn bị cùng một tài khoản có sudo và VMware Tools hoặc open-vm-tools cho các VM. Cài sẵn các gói cần thiết khi golden VM còn có mạng.

~~~bash
sudo apt update
sudo apt install open-vm-tools openssh-server netplan.io nftables iproute2 iperf traceroute tcpdump frr strongswan
~~~

Tạo “.local/vmware-inventory.json” trong thư mục repo theo ví dụ sau. Khai báo VMX tuyệt đối cho cả 14 thiết bị. Mỗi thiết bị trỏ tới một VM lab riêng biệt. TV dùng tên tệp “IPNET-TV.vmx”.

~~~json
{
  "golden_vmx": "D:/lab/Golden/Golden.vmx",
  "devices": {
    "R1": {"vmx": "D:/lab/R1/R1.vmx"},
    "R2": {"vmx": "D:/lab/R2/R2.vmx"},
    "R3": {"vmx": "D:/lab/R3/R3.vmx"},
    "R4": {"vmx": "D:/lab/R4/R4.vmx"},
    "R5": {"vmx": "D:/lab/R5/R5.vmx"},
    "R6": {"vmx": "D:/lab/R6/R6.vmx"},
    "R7": {"vmx": "D:/lab/R7/R7.vmx"},
    "R8": {"vmx": "D:/lab/R8/R8.vmx"},
    "R9": {"vmx": "D:/lab/R9/R9.vmx"},
    "PC1": {"vmx": "D:/lab/PC1/PC1.vmx"},
    "PC2": {"vmx": "D:/lab/PC2/PC2.vmx"},
    "PC3": {"vmx": "D:/lab/PC3/PC3.vmx"},
    "PC4": {"vmx": "D:/lab/PC4/PC4.vmx"},
    "TV": {"vmx": "D:/lab/TV/IPNET-TV.vmx"}
  }
}
~~~

## Nạp địa chỉ và cấu hình định tuyến

Tắt các VM lab và thoát Workstation trước bước “wire”. Chạy từng dòng trong CMD tại repo. “wire” ghi LAN Segment theo CSV, gồm card VMXNET3 trên L04 và các cổng TV. “stage” nạp netplan, FRR và firewall từ cấu hình dựng trong repo. Có thể đặt các gói đã tải trước trong “.runtime/baseline/packages.tar.gz” nếu guest còn thiếu gói.

~~~cmd
python -m scripts.vmware.baseline wire R1 R2 R3 R4 R5 R6 R7 R8 R9 PC1 PC2 PC3 PC4 TV
python -m scripts.vmware.multicast start
python -m scripts.vmware.baseline stage R1 R2 R3 R4 R5 R6 R7 R8 R9 PC1 PC2 PC3 PC4 TV
python -m scripts.vmware.multicast stop
python -m scripts.vmware.multicast start
python -m scripts.vmware.multicast setup
python -m scripts.vmware.multicast profile TV-R5
python -m scripts.vmware.peering scenario SC-P0
python -m scripts.vmware.baseline check
~~~

Các bộ lệnh [demo trực tiếp](../../LENH_DEMO_TREN_VM.md) dùng cấu hình đã lưu. Ở lần dựng đầu, dùng bộ kiểm tra VPN để tạo và cài PSK riêng trên R1/R8, rồi tắt tunnel. Chạy từng test liên quan đến định tuyến lần lượt.

~~~cmd
python -m scripts.vmware.peering check
python -m scripts.vmware.vpn check
python -m scripts.vmware.multicast check --move-source --peering-regression
python -m scripts.vmware.qos --path tier1
python -m scripts.vmware.qos --path peer --profile A
~~~

## Bật SSH từ laptop Windows

Xem adapter VMware host-only VMnet1 trong “ipconfig”. Các lệnh dưới dùng ví dụ Windows ở “192.168.30.1/24”. Nếu máy khác dùng dải VMnet1 khác, thay tham số “--host” và giữ địa chỉ đuôi theo output của lệnh “plan”. Kiểm tra các địa chỉ đuôi 11–19, 21–24 và 31 còn trống ngoài pool DHCP của VMnet1.

Đặt một public key Ed25519 trên Windows tại “%USERPROFILE%\.ssh\id_ed25519.pub” hoặc chỉ định tệp bằng “--public-key”. Để kiểm tra bằng khóa có passphrase, nạp khóa vào “ssh-agent” trước. Lệnh “apply” hỏi tài khoản Linux lab, có thể tắt mềm rồi bật lại guest để thêm card, và xác minh hostname bằng OpenSSH sau khi cấu hình.

~~~cmd
python -m scripts.vmware.hostssh plan --host 192.168.30.1/24
python -m scripts.vmware.hostssh apply --host 192.168.30.1/24
~~~

“apply” thêm “hostssh0” trên VMnet1 và giữ card “mgmt0” hiện có. Cổng mới chỉ nhận TCP 22 từ IP Windows đã chỉ định và chặn forwarding. Khóa máy chủ SSH được đọc qua VMware Tools trước khi thêm vào “known_hosts”. Sau khi cấu hình, chạy “ssh minh@192.168.30.12” từ CMD để mở R2. Tài khoản và địa chỉ của laptop khác có thể khác.

Danh sách đầy đủ ở [lệnh demo](../../LENH_DEMO_TREN_VM.md). Sơ đồ [IPv4 theo từng thiết bị](../architecture/SO_DO_MANG_IP.png) thể hiện cả cổng dữ liệu, loopback, cổng quản trị gốc và cổng SSH.
