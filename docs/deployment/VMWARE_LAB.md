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
  "vmnet1_host": "192.168.30.1/24",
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

VMware dùng một card quản trị `mgmt0` trên VMnet1 (host-only) cho mỗi VM. Trường `vmnet1_host` lấy theo địa chỉ IPv4 và độ dài tiền tố của VMnet1 trong Windows. Mặc định là `192.168.30.1/24`. VMware giữ số cuối của IP quản trị trong CSV và dùng dải VMnet1 thay cho dải của VirtualBox. Ví dụ R2 dùng `192.168.30.12/24`. Các IP dữ liệu và loopback giữ nguyên theo CSV.

Nếu chuyển từ bản VMware đã có hai card quản trị, chuyển thẳng tới mục **Bật SSH từ laptop Windows** để giữ cấu hình đang dùng. Các bước dưới đây dành cho lần dựng mới.

Tắt các VM lab và thoát Workstation trước bước “wire”. Chạy từng dòng trong CMD tại repo. “wire” nối card quản trị vào VMnet1 và các card dữ liệu vào LAN Segment theo CSV. “stage” nạp netplan, FRR và firewall từ cấu hình dựng trong repo. Có thể đặt các gói đã tải trước trong “.runtime/baseline/packages.tar.gz” nếu guest còn thiếu gói.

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

Kiểm tra VMnet1 bằng `ipconfig` trên Windows. Nếu dùng VMnet1 khác, đặt `vmnet1_host` trong tệp inventory cục bộ trước khi dựng và dùng cùng giá trị cho `--host`. Kiểm tra các địa chỉ đuôi 11–19, 21–24 và 31 nằm ngoài pool DHCP và không bị máy khác chiếm. Với VM đang Suspend, chọn Resume trước khi chạy `plan`.

Đặt một public key Ed25519 trên Windows tại “%USERPROFILE%\.ssh\id_ed25519.pub” hoặc chỉ định tệp bằng “--public-key”. Để kiểm tra bằng khóa có passphrase, nạp khóa vào “ssh-agent” trước. Lưu công việc trong guest trước khi chạy `apply` vì lệnh sẽ tắt mềm và khởi động lại VM. Có thể thêm tên máy, chẳng hạn `PC4`, vào cuối mỗi dòng để chạy thử trên một máy.

~~~cmd
python -m scripts.vmware.hostssh plan --host 192.168.30.1/24
python -m scripts.vmware.hostssh apply --host 192.168.30.1/24
~~~

`apply` dùng VMware Tools để lưu cấu hình cũ vào `/var/backups/ipnet-vmnet1.*` trong guest. Khi chuyển từ bản hai card, lệnh sao lưu VMX trong `.local/vmnet1-backup/`, chuyển `mgmt0` sang VMnet1 và gỡ card phụ `hostssh0`. Mỗi máy giữ IP SSH cũ. Cổng quản trị không có default gateway, chỉ nhận kết nối SSH mới từ IP Windows đã chỉ định và chặn chuyển tiếp theo cả hai chiều. Khóa máy chủ được đối chiếu qua VMware Tools trước khi OpenSSH kiểm tra hostname.

Trên CMD, chạy `ssh minh@192.168.30.12 "hostname; ip -br -4 addr; ip route"`. R2 phải có `mgmt0` tại `192.168.30.12/24`, loopback `10.1.255.2/32` và các cổng dữ liệu. Kiểm tra không còn `hostssh0` hoặc default route qua `mgmt0`. Xem [lệnh cho cả 14 máy](../../LENH_DEMO_TREN_VM.md).

Trong [sơ đồ IPv4](../architecture/SO_DO_MANG_IP.png), dòng **SSH** chính là địa chỉ của `mgmt0`. Để xuất lại PNG trên Windows có Pillow, chạy `python -m scripts.vmware.diagram` từ thư mục repo. Bản Markdown dùng trực tiếp PNG này. Thay cả ảnh nhúng trong bản Word khi thay đổi sơ đồ.
