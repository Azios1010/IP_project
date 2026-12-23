# Lệnh demo trực tiếp trên máy ảo

Bật **R1–R9, PC1–PC4 và TV** từ VMware Library. Chạy các lệnh Linux trong console VMware hoặc cửa sổ SSH của thiết bị ghi trên từng khối. Thứ tự demo là **mạng gốc → peering → VPN → multicast → QoS**. Các khối thay đổi tạm thời có lệnh hoàn nguyên ở cuối phần.

## Mở SSH từ CMD trên Windows

Mỗi lệnh mở một phiên SSH và trả về dấu nhắc Linux của thiết bị đó. Mở CMD riêng cho từng máy cần chạy lệnh đồng thời. Gõ “exit” để về CMD. Cấu hình này dùng VMnet1 host-only, Windows ở “192.168.30.1/24”. Nếu dựng lab trên laptop khác, dùng dải VMnet1 và tài khoản của máy đó. [Cách dựng VMware và SSH](docs/deployment/VMWARE_LAB.md)

| Máy | Lệnh gõ trong CMD |
| --- | --- |
| R1 | ssh minh@192.168.30.11 |
| R2 | ssh minh@192.168.30.12 |
| R3 | ssh minh@192.168.30.13 |
| R4 | ssh minh@192.168.30.14 |
| R5 | ssh minh@192.168.30.15 |
| R6 | ssh minh@192.168.30.16 |
| R7 | ssh minh@192.168.30.17 |
| R8 | ssh minh@192.168.30.18 |
| R9 | ssh minh@192.168.30.19 |
| PC1 | ssh minh@192.168.30.21 |
| PC2 | ssh minh@192.168.30.22 |
| PC3 | ssh minh@192.168.30.23 |
| PC4 | ssh minh@192.168.30.24 |
| TV | ssh minh@192.168.30.31 |

## Sơ đồ và địa chỉ IP

Sơ đồ giữ Tier 1 ở trên, ISP 1 và ISP 2 ở dưới như trong đề. Dòng SSH ghi IP của cổng quản trị duy nhất (mgmt0). Các router có thêm địa chỉ loopback (lo). TV nối một LAN nguồn mỗi lần.

![Sơ đồ 3 AS với địa chỉ IPv4 theo thiết bị](docs/architecture/SO_DO_MANG_IP.png)

## 1. Mạng gốc, RIP, OSPF và BGP

Nếu vừa demo peering ở buổi trước, áp **P0** theo phần 2 trước khi bắt đầu.

**Trên từng PC**, xem IP data và default gateway.

~~~bash
ip -br -4 addr show dev data0
ip -4 route show default
~~~

| PC | IP data | Gateway |
| --- | --- | --- |
| PC1 | 10.1.1.10/24 | 10.1.1.1 |
| PC2 | 10.1.2.10/24 | 10.1.2.1 |
| PC3 | 10.3.1.10/24 | 10.3.1.1 |
| PC4 | 10.3.2.10/24 | 10.3.2.1 |

**R1 và R2** xem route học qua RIP. **R5 và R8** xem láng giềng OSPF và route học qua OSPF.

~~~bash
# R1, R2
sudo vtysh -c 'show ip rip'
sudo vtysh -c 'show ip route rip'

# R5, R8
sudo vtysh -c 'show ip ospf neighbor'
sudo vtysh -c 'show ip route ospf'
~~~

**R2, R4, R5, R6 và R7** xem bảng BGP. Tại R5, xem hai aggregate ISP trong bảng BGP. Tại R2 và R7, P0 giữ phiên transit Established và tắt phiên trực tiếp.

~~~bash
sudo vtysh -c 'show bgp ipv4 unicast summary'
sudo vtysh -c 'show bgp ipv4 unicast'
~~~

**Ma trận 12 chiều.** Gõ đúng dòng ở từng PC. Gói đi từ cổng “data0”.

~~~bash
# PC1
for ip in 10.1.2.10 10.3.1.10 10.3.2.10; do ping -I data0 -c 3 -W 2 "$ip"; done
# PC2
for ip in 10.1.1.10 10.3.1.10 10.3.2.10; do ping -I data0 -c 3 -W 2 "$ip"; done
# PC3
for ip in 10.1.1.10 10.1.2.10 10.3.2.10; do ping -I data0 -c 3 -W 2 "$ip"; done
# PC4
for ip in 10.1.1.10 10.1.2.10 10.3.1.10; do ping -I data0 -c 3 -W 2 "$ip"; done
~~~

**PC1** xem đường đi qua Tier 1. Đọc các hop “10.255.24.2” (R4), “10.2.45.2” (R5) và “10.2.56.2” (R6).

~~~bash
sudo traceroute -I -n -N 1 -z 100 -q 2 -w 2 10.3.1.10
~~~

## 2. Peering và failover

### P0 — tắt peering trực tiếp

**R2**

~~~bash
sudo vtysh -c 'configure terminal' -c 'router bgp 65010' \
  -c 'neighbor 10.255.27.2 shutdown' -c 'end'
sudo ip link set dev to-r7 down
~~~

**R7**

~~~bash
sudo vtysh -c 'configure terminal' -c 'router bgp 65020' \
  -c 'neighbor 10.255.27.1 shutdown' -c 'end'
sudo ip link set dev to-r2 down
~~~

### P1, P2 và PA — bật peering và đổi LOCAL_PREF

Dán khối tương ứng vào hai router. Lần đầu dùng giá trị “200” trên cả hai máy. Khi chuyển kịch bản, chạy lại hai khối với giá trị theo bảng.

| Kịch bản | PEER_LP ở R2 | PEER_LP ở R7 | R2 đi tới PC3 | R7 đi tới PC1 |
| --- | --- | --- | --- | --- |
| P1 | 200 | 200 | “to-r7” | “to-r2” |
| P2 | 50 | 50 | “to-r4” | “to-r6” |
| PA | 200 | 50 | “to-r7” | “to-r6” |

**R2**

~~~bash
PEER_LP=200
sudo ip link set dev to-r7 up
sudo vtysh -c 'configure terminal' \
  -c 'route-map RM-R2-FROM-R7 permit 10' -c "set local-preference $PEER_LP" -c 'exit' \
  -c 'route-map RM-R2-FROM-R4 permit 10' -c 'set local-preference 100' -c 'exit' \
  -c 'router bgp 65010' -c 'no neighbor 10.255.27.2 shutdown' -c 'end' \
  -c 'clear bgp ipv4 unicast * soft in'
~~~

**R7**

~~~bash
PEER_LP=200
sudo ip link set dev to-r2 up
sudo vtysh -c 'configure terminal' \
  -c 'route-map RM-R7-FROM-R2 permit 10' -c "set local-preference $PEER_LP" -c 'exit' \
  -c 'route-map RM-R7-FROM-R6 permit 10' -c 'set local-preference 100' -c 'exit' \
  -c 'router bgp 65020' -c 'no neighbor 10.255.27.1 shutdown' -c 'end' \
  -c 'clear bgp ipv4 unicast * soft in'
~~~

**Kiểm tra sau mỗi lần đổi kịch bản.** Chờ peering hiện “Established” hoặc có số prefix nhận ở phiên trực tiếp trước khi đọc P1, P2 hay PA.

~~~bash
# R2
sudo vtysh -c 'show bgp ipv4 unicast summary'
sudo vtysh -c 'show bgp ipv4 unicast 10.3.0.0/16'
ip route get 10.3.1.10

# R7
sudo vtysh -c 'show bgp ipv4 unicast summary'
sudo vtysh -c 'show bgp ipv4 unicast 10.1.0.0/16'
ip route get 10.1.1.10

# PC1
sudo traceroute -I -n -N 1 -z 100 -q 2 -w 2 10.3.1.10
# PC3, để thấy chiều ngược trong PA
sudo traceroute -I -n -N 1 -z 100 -q 2 -w 2 10.1.1.10
~~~

Ở P1, R2 chọn AS_PATH “65020”. Ở P2, nó chọn “65000 65020” vì LOCAL_PREF 100 của transit cao hơn 50 của peering. Khi trình bày bộ lọc quảng bá, xem mỗi ISP chỉ gửi aggregate của mình.

~~~bash
# R2
sudo vtysh -c 'show bgp ipv4 unicast neighbors 10.255.27.2 advertised-routes'
sudo vtysh -c 'show bgp ipv4 unicast neighbors 10.255.24.2 advertised-routes'
# R7
sudo vtysh -c 'show bgp ipv4 unicast neighbors 10.255.27.1 advertised-routes'
sudo vtysh -c 'show bgp ipv4 unicast neighbors 10.255.67.1 advertised-routes'
~~~

### P3 và P4 — thử mất link và khôi phục

Đưa hai router về **P1**. Giữ ping chạy trên **PC1**, rồi hạ cổng trực tiếp ở hai đầu. Khi kiểm tra thấy traffic đi qua Tier 1, bật lại hai cổng và chờ phiên eBGP khôi phục.

~~~bash
# PC1, giữ chạy trong lúc đổi link
sudo ping -D -i 0.2 -W 2 10.3.1.10

# P3 — R2
sudo ip link set dev to-r7 down
ip route get 10.3.1.10
# P3 — R7
sudo ip link set dev to-r2 down
ip route get 10.1.1.10

# P4 — R2
sudo ip link set dev to-r7 up
# P4 — R7
sudo ip link set dev to-r2 up
~~~

Kiểm tra lại BGP và đường đi bằng khối ở trên. “icmp_seq” trên PC1 cho thấy gói nào bị mất. Nhấn Ctrl+C để dừng ping. Có thể chạy lại ma trận 12 chiều ở P1 và P2.

## 3. VPN giữa LAN PC1 và PC3

### Khởi tạo IKEv2 rồi bật GRE

Đặt underlay ở **P1**. Trên **R1 và R8**, chạy các lệnh sau để dùng cấu hình IPsec đã lưu.

~~~bash
sudo systemctl start strongswan-starter
sudo ipsec rereadsecrets
sudo ipsec reload
~~~

**R1** chủ động thiết lập SA. Chờ dòng xác nhận CHILD_SA. Hãy sửa lỗi IKE nếu bước này thất bại trước khi thêm tuyến qua GRE.

~~~bash
sudo ipsec up ipnet-gre
sudo ipsec status ipnet-gre
~~~

Trên **R1**, đặt bốn biến sau. Trên **R8**, dùng khối kế tiếp.

~~~bash
# R1
LOCAL=10.1.255.1
PEER=10.3.255.8
OVERLAY=172.16.0.1
REMOTE_LAN=10.3.1.0/24
~~~

~~~bash
# R8
LOCAL=10.3.255.8
PEER=10.1.255.1
OVERLAY=172.16.0.2
REMOTE_LAN=10.1.1.0/24
~~~

**R1 và R8**, dán cùng khối dưới vào console vừa đặt biến. Hai rule DROP bảo vệ tunnel nếu SA biến mất giữa buổi demo.

~~~bash
sudo iptables -C OUTPUT -s "$LOCAL" -d "$PEER" -p gre -m policy --dir out --pol none -m comment --comment ipnet-gre-guard -j DROP 2>/dev/null ||
  sudo iptables -I OUTPUT -s "$LOCAL" -d "$PEER" -p gre -m policy --dir out --pol none -m comment --comment ipnet-gre-guard -j DROP
sudo iptables -C INPUT -s "$PEER" -d "$LOCAL" -p gre -m policy --dir in --pol none -m comment --comment ipnet-gre-guard -j DROP 2>/dev/null ||
  sudo iptables -I INPUT -s "$PEER" -d "$LOCAL" -p gre -m policy --dir in --pol none -m comment --comment ipnet-gre-guard -j DROP
ip link show dev gre-vpn >/dev/null 2>&1 ||
  sudo ip tunnel add gre-vpn mode gre local "$LOCAL" remote "$PEER" ttl 64
sudo ip link set dev gre-vpn mtu 1400 up
sudo ip addr replace "$OVERLAY/30" dev gre-vpn
sudo ip route replace "$REMOTE_LAN" dev gre-vpn
sudo iptables -t mangle -C FORWARD -o gre-vpn -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu 2>/dev/null ||
  sudo iptables -t mangle -A FORWARD -o gre-vpn -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu
~~~

### Chứng minh tunnel và mã hóa

~~~bash
# R1 — outer đi to-r2, inner đi gre-vpn
ip route get 10.3.255.8
ip route get 10.3.1.10
ip -d tunnel show gre-vpn
sudo ipsec status ipnet-gre
sudo ip -s xfrm state list nokeys

# R8 — kiểm tra chiều về
ip route get 10.1.1.10
~~~

**R2** bắt ESP ở P1 trước. Trong khi capture chờ, chạy ping ở **PC1**.

~~~bash
# R2 ở P1
sudo tcpdump -ni to-r7 -c 12 'ip proto 50 and host 10.1.255.1 and host 10.3.255.8'
# PC1
sudo ping -c 10 -i 0.35 -W 2 10.3.1.10
~~~

Chuyển R2 và R7 sang **P2** theo phần 2. Lặp lại phép thử, lần này capture trên “to-r4”.

~~~bash
# R2 ở P2
sudo tcpdump -ni to-r4 -c 12 'ip proto 50 and host 10.1.255.1 and host 10.3.255.8'
# PC1
sudo ping -c 10 -i 0.35 -W 2 10.3.1.10
# PC3 — kiểm tra chiều về
ping -c 3 -W 2 10.1.1.10
# R1 — so số byte trước và sau
sudo ip -s xfrm state list nokeys
~~~

### Tắt VPN và chứng minh unicast trở lại

**R1 và R8**, ở mỗi console đã đặt biến, chạy trước các lệnh gỡ overlay. Sau khi gỡ ở cả hai đầu, chạy khối dưới cùng trên cả hai đầu để tắt SA và gỡ rule.

~~~bash
sudo ip route del "$REMOTE_LAN" dev gre-vpn 2>/dev/null || true
sudo ip tunnel del gre-vpn 2>/dev/null || true
sudo iptables -t mangle -D FORWARD -o gre-vpn -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu 2>/dev/null || true
~~~

~~~bash
sudo ipsec down ipnet-gre
sudo iptables -D OUTPUT -s "$LOCAL" -d "$PEER" -p gre -m policy --dir out --pol none -m comment --comment ipnet-gre-guard -j DROP 2>/dev/null || true
sudo iptables -D INPUT -s "$PEER" -d "$LOCAL" -p gre -m policy --dir in --pol none -m comment --comment ipnet-gre-guard -j DROP 2>/dev/null || true
sudo ip xfrm state list nokeys
~~~

Đầu nào nhận gói xóa SA từ đầu kia trước có thể báo kết nối đã đóng. Trên **R1** kiểm tra lại “ip route get 10.3.1.10”. Với **P2** vẫn bật, mở capture dưới đây và ping từ PC1. R2 lúc này thấy ICMP với IP của hai PC.

~~~bash
# R2
sudo tcpdump -ni to-r4 -c 6 'icmp and host 10.1.1.10 and host 10.3.1.10'
# PC1
ping -c 3 -W 2 10.3.1.10
~~~

## 4. Multicast TV và đổi nguồn

Đặt **P0**, TV ở LAN Segment “ipn-L14”, địa chỉ “10.2.10.10/24”. Dùng “iperf” bản 2 trên TV và các PC. Kiểm tra “iperf --version” trên TV trước buổi demo. Nếu TV chưa có lệnh này, dùng cặp lệnh Perl ở cuối phần multicast, trên cả TV và các PC. [Cú pháp multicast của iperf 2.0.13](https://www.mail-archive.com/iperf-users%40lists.sourceforge.net/msg01067.html) · [Cú pháp TTL của iperf](https://iperf.fr/iperf-doc.php)

### Join, phát, nhân bản và leave

**PC3** chạy trước. Trên các PC, “ip route get 239.1.1.1” phải chỉ cổng “data0”.

~~~bash
ip route get 239.1.1.1
iperf -s -u -B 239.1.1.1 -p 5500 -i 1
~~~

~~~bash
# R5 — cột I am RP là yes
sudo vtysh -c 'show ip pim rp-info'
sudo vtysh -c 'show ip pim neighbor'
# R8 — trước khi bật sender
sudo vtysh -c 'show ip igmp groups'
sudo vtysh -c 'show ip pim upstream'
~~~

**TV** bắt đầu phát.

~~~bash
ip -br -4 addr show dev data0
iperf -c 239.1.1.1 -u -B 10.2.10.10 -p 5500 -T 16 -b 200k -l 512 -t 180 -i 1
~~~

**PC4, PC1 và PC2** chạy lần lượt cùng lệnh join của PC3. Giữ TV phát và xem cột Input/Output trên R7. Dùng “Ctrl+C” trên PC4 rồi chạy lại lệnh trên R7. Nhánh “to-r9” biến mất sau khi PIM prune. PC3 vẫn còn nhánh “to-r8”.

~~~bash
# R8
sudo vtysh -c 'show ip mroute 239.1.1.1'
sudo vtysh -c 'show ip pim upstream-rpf'
# R7
sudo vtysh -c 'show ip mroute 239.1.1.1'
# R8 — nếu cần hiện trực tiếp IP nguồn trên LAN PC3
sudo tcpdump -ni lan0 -c 6 'udp dst host 239.1.1.1 and dst port 5500'
~~~

Khi cả PC3 và PC4 nhận, R7 có cổng vào “to-r6” và hai cổng ra “to-r8”, “to-r9”. Có thể chuyển P1 → P2 → P0 khi TV phát và xem lại lệnh trên R7. Cây multicast về TV tiếp tục qua Tier 1.

### Đổi địa chỉ TV rồi dời TV giữa các router

**Bước 1.** Dừng sender trên TV bằng Ctrl+C. Giữ nguyên receiver PC3. Thêm địa chỉ phụ và phát từ địa chỉ mới.

~~~bash
# TV còn ở R5
sudo ip addr add 10.2.10.20/24 dev data0
iperf -c 239.1.1.1 -u -B 10.2.10.20 -p 5500 -T 16 -b 200k -l 512 -t 180 -i 1
~~~

**Bước 2.** Dừng sender. Trên TV chạy “sudo poweroff”, chờ tắt rồi đổi **Network Adapter 2** của TV sang **LAN Segment “ipn-L15”** trong VMware. Bật lại TV. Chỉ thao tác với TV, giữ receiver PC3 đang mở.

~~~bash
# TV nối R4
sudo ip addr del 10.2.10.10/24 dev data0 2>/dev/null || true
sudo ip addr replace 10.2.11.10/24 dev data0
sudo ip route replace default via 10.2.11.1 dev data0
ping -c 2 -W 2 10.2.11.1
iperf -c 239.1.1.1 -u -B 10.2.11.10 -p 5500 -T 16 -b 200k -l 512 -t 180 -i 1
~~~

**Bước 3.** Lặp lại tắt TV, đổi Network Adapter 2 sang **“ipn-L16”**, bật lại rồi chạy.

~~~bash
# TV nối R6
sudo ip addr del 10.2.10.10/24 dev data0 2>/dev/null || true
sudo ip addr replace 10.2.12.10/24 dev data0
sudo ip route replace default via 10.2.12.1 dev data0
ping -c 2 -W 2 10.2.12.1
iperf -c 239.1.1.1 -u -B 10.2.12.10 -p 5500 -T 16 -b 200k -l 512 -t 180 -i 1
~~~

~~~bash
# R5 — sau mỗi lần dời nguồn
sudo vtysh -c 'show ip mroute 239.1.1.1'
sudo vtysh -c 'show ip pim upstream-rpf'
~~~

Đọc địa chỉ nguồn trên PC3 hoặc capture tại R8. Sau đó dừng các receiver trong khi TV đang phát, chờ prune và xem cột Output tại R5. Cuối phần, dừng sender, tắt TV rồi trả Network Adapter 2 về **“ipn-L14”**. Khi bật lại TV, IP gốc “10.2.10.10/24” được nạp lúc khởi động.

### Dự phòng nếu TV thiếu iperf

Dùng cặp lệnh này thay cho sender và receiver iperf ở phần 4. Trên các PC, nó join group theo IP của chính interface “data0”. Trên TV, đổi biến “SRC” theo IP nguồn muốn phát, giữ nguyên receiver trên PC3.

~~~bash
# PC1, PC2, PC3 và PC4
DATA_IP=$(ip -o -4 addr show dev data0 scope global | awk 'NR==1 {split($4,a,"/"); print a[1]}')
perl -MSocket=:DEFAULT,IPPROTO_IP,IPPROTO_UDP,IP_ADD_MEMBERSHIP -e '
  socket(my $s, AF_INET, SOCK_DGRAM, IPPROTO_UDP) or die "socket: $!";
  bind($s, sockaddr_in(5500, INADDR_ANY)) or die "bind: $!";
  setsockopt($s, IPPROTO_IP, IP_ADD_MEMBERSHIP, inet_aton("239.1.1.1").inet_aton($ARGV[0])) or die "join: $!";
  $|=1;
  print "JOIN 239.1.1.1 via $ARGV[0]\n";
  while (defined(my $peer = recv($s, my $message, 2048, 0))) {
    my ($port, $ip) = sockaddr_in($peer);
    print inet_ntoa($ip), " ", $message, "\n";
  }
' "$DATA_IP"
~~~

~~~bash
# TV — dùng 10.2.10.20, 10.2.11.10 hoặc 10.2.12.10 sau khi đổi nguồn
SRC=10.2.10.10
perl -MSocket=:DEFAULT,IPPROTO_IP,IPPROTO_UDP,IP_MULTICAST_IF,IP_MULTICAST_TTL -e '
  my $ip = inet_aton($ARGV[0]) or die "Invalid data IP";
  socket(my $s, AF_INET, SOCK_DGRAM, IPPROTO_UDP) or die "socket: $!";
  bind($s, sockaddr_in(0, $ip)) or die "bind: $!";
  setsockopt($s, IPPROTO_IP, IP_MULTICAST_IF, $ip) or die "interface: $!";
  setsockopt($s, IPPROTO_IP, IP_MULTICAST_TTL, pack("C",16)) or die "TTL: $!";
  my $dst = sockaddr_in(5500, inet_aton("239.1.1.1"));
  $|=1;
  for (my $seq=1; ; ++$seq) {
    my $message = "TV seq=$seq";
    send($s, $message, 0, $dst) or die "send: $!";
    print "$ARGV[0] $message\n";
    sleep 1;
  }
' "$SRC"
~~~

## 5. QoS so FIFO với HTB

Để VPN đã tắt và dừng các luồng TV trước khi đo. Demo **Q1 với P2** trước. Cổng shape là **R4 “to-r5”**, đủ bốn luồng cùng đi qua. Demo **Q2 với P1** nếu còn thời gian. Cổng shape là **R2 “to-r7”**, chỉ F1–F3 cạnh tranh tại đây, còn F4 đi trong Tier 1.

### Bật bốn iperf server

Giữ bốn server mở trong cả hai lượt. Đọc kết quả goodput và lost/total bên receiver.

~~~bash
# PC3 — F1
iperf -s -u -B 10.3.1.10 -p 5001 -l 1470 -i 5
# PC4 — F2
iperf -s -u -B 10.3.2.10 -p 5002 -l 1470 -i 5
# R7 — F3
iperf -s -u -B 10.3.255.7 -p 5003 -l 1470 -i 5
# R6 — F4
iperf -s -u -B 10.2.255.6 -p 5004 -l 1470 -i 5
~~~

### Định nghĩa lệnh cài hàng đợi ngay trong console của router

Dán khối này một lần trên **R4** cho Q1, hoặc **R2** cho Q2. Nó tạo một hàm Bash chạy các lệnh “tc” ở ngay router đó. Sắp xếp hàng đợi FIFO hoặc HTB theo các lệnh bên dưới.

~~~bash
qos_lab() (
  set -e
  mode=$1
  dev=$2
  sudo -v
  if tc qdisc show dev "$dev" | grep -q 'qdisc htb 1: root'; then
    sudo tc qdisc del dev "$dev" root
  fi
  sudo tc qdisc replace dev "$dev" root handle 1: htb default 60
  sudo tc class add dev "$dev" parent 1: classid 1:1 htb rate 20mbit ceil 20mbit
  add_class() {
    sudo tc class add dev "$dev" parent 1:1 classid "1:$1" htb rate "$2"mbit ceil 20mbit prio "$3"
    sudo tc qdisc add dev "$dev" parent "1:$1" pfifo limit "$4"
  }
  add_class 10 1 0 50
  if [ "$mode" = fifo ]; then
    add_class 60 19 1 200
  else
    add_class 20 7 1 50
    add_class 30 7 1 50
    add_class 40 2 2 40
    add_class 50 2 2 40
    add_class 60 1 3 20
  fi
  filter_control() {
    proto=$1
    pref=$2
    shift 2
    sudo tc filter add dev "$dev" protocol "$proto" parent 1: pref "$pref" u32 "$@" flowid 1:10
  }
  filter_control arp 10 match u32 0 0
  filter_control ip 11 match ip protocol 89 0xff
  filter_control ip 12 match ip protocol 103 0xff
  filter_control ip 13 match ip protocol 2 0xff
  filter_control ip 14 match ip protocol 6 0xff match ip sport 179 0xffff
  filter_control ip 15 match ip protocol 6 0xff match ip dport 179 0xffff
  filter_control ip 16 match ip tos 0xc0 0xfc
  if [ "$mode" = htb ]; then
    add_flow() {
      sudo tc filter add dev "$dev" protocol ip parent 1: pref "$1" u32 \
        match ip protocol 17 0xff match ip src "$2/32" match ip dst "$3/32" \
        match ip dport "$4" 0xffff flowid "1:$5"
    }
    add_flow 17 10.1.1.10 10.3.1.10 5001 20
    add_flow 18 10.1.2.10 10.3.2.10 5002 30
    add_flow 19 10.1.255.2 10.3.255.7 5003 40
    add_flow 20 10.2.255.4 10.2.255.6 5004 50
  fi
)
~~~

### Lượt FIFO, sau đó lượt HTB

**Q1, R4.** Lượt đầu dùng FIFO. Chạy bốn client ở mục tiếp theo, chờ chúng kết thúc và ghi kết quả.

~~~bash
qos_lab fifo to-r5
~~~

Lượt hai dùng HTB. Chạy lại bốn client với cùng mức tải.

~~~bash
qos_lab htb to-r5
~~~

**Q2, R2.** Gỡ shaper Q1 trước, chuyển P1 và tăng send buffer trước khi phát F3 tại chính R2. Lượt đầu dùng FIFO.

~~~bash
QOS_WMEM_OLD=$(sysctl -n net.core.wmem_max)
sudo sysctl -w net.core.wmem_max=1048576
qos_lab fifo to-r7
~~~

Sau khi đã ghi kết quả FIFO, chuyển sang HTB và chạy lại bốn client.

~~~bash
qos_lab htb to-r7
~~~

### Bốn client phát cùng lúc

Đây là **profile A**. Mở sẵn bốn console, chạy các lệnh gần nhau để có cùng khoảng đo. Có thể dùng “-t 70” ở cả bốn client và bỏ 10 giây đầu khi ghi số. Để chạy **profile B trên Q1**, đổi “-b 6m” thành “-b 10m” ở PC1 và PC2, giữ F3/F4 ở 15 Mbit/s. Chạy lại cả FIFO và HTB cho profile B.

~~~bash
# PC1 — F1, gõ ở PC1
iperf -c 10.3.1.10 -u -B 10.1.1.10 -p 5001 -b 6m -l 1470 -t 45 -i 5
# PC2 — F2
iperf -c 10.3.2.10 -u -B 10.1.2.10 -p 5002 -b 6m -l 1470 -t 45 -i 5
# R2 — F3 ở Q1
iperf -c 10.3.255.7 -u -B 10.1.255.2 -p 5003 -b 15m -l 1470 -t 45 -i 5
# R4 — F4, cho cả Q1 và Q2
iperf -c 10.2.255.6 -u -B 10.2.255.4 -p 5004 -b 15m -l 1470 -t 45 -i 5
~~~

**Riêng Q2, thay lệnh F3 ở R2** bằng lệnh có “-w 1048576”. Chạy cùng lúc với F1, F2, F4 như trên.

~~~bash
iperf -c 10.3.255.7 -u -B 10.1.255.2 -p 5003 -b 15m -w 1048576 -l 1470 -t 45 -i 5
~~~

**Kiểm tra trong lúc phát.** Đọc qdisc backlog/drop và class “1:20” cho F1, “1:30” cho F2. Khi trình bày kết quả, so số ở PC3/PC4 giữa hai lượt. Cả hai lượt đều giới hạn chung 20 Mbit/s. Hai class 7 Mbit/s ở lượt HTB bảo vệ các luồng ưu tiên khi có cạnh tranh.

~~~bash
# R4, Q1
sudo tc -s qdisc show dev to-r5
sudo tc -s class show dev to-r5
sudo tc filter show dev to-r5 parent 1:
sudo vtysh -c 'show ip ospf neighbor'
sudo vtysh -c 'show bgp ipv4 unicast summary'
sudo vtysh -c 'show ip pim neighbor'

# R2, Q2
sudo tc -s qdisc show dev to-r7
sudo tc -s class show dev to-r7
sudo tc filter show dev to-r7 parent 1:
sudo vtysh -c 'show bgp ipv4 unicast summary'
~~~

### Các phép thử thêm

- **Trần đường truyền.** Gỡ shaper trên cổng đang thử, giữ server PC3 chạy và trên PC1 chạy “iperf -c 10.3.1.10 -u -B 10.1.1.10 -p 5001 -b 80m -l 1470 -t 45 -i 5”. Trên Q2, đọc các khoảng sau 30 giây warm-up. Trong số liệu của lab, trần trước khi shape vượt 60 Mbit/s ở cả hai đường.
- **Đo tải thấp và kiểm tra phân lớp.** Bật HTB, chạy cả bốn client với cùng “-b 2m” rồi đọc lại class counter. Ở Q2, F4 đi qua Tier 1 nên class F4 tại R2 không có tải của luồng đó.
- **Mượn băng thông ở Q1.** Bật HTB và chạy F1/F2 ở 10 Mbit/s với “-t 90”. Sau khoảng 30 giây, chạy F3/F4 với “-t 30”. Tại PC3/PC4, xem ba giai đoạn trước, trong và sau khi F3/F4 chạy. F1/F2 giảm về gần phần bảo đảm khi có tải nền và tăng lại khi tải nền dừng.
- **Kiểm tra tích hợp.** Khi HTB vẫn bật trên R4, dừng các client QoS. Chạy ping PC1 → PC3, cho PC3 join multicast và bật TV theo phần 4. Xem lại bảng multicast ở R7 để chứng minh hai chức năng vẫn hoạt động khi có shaper.

### Gỡ QoS và kết thúc

Ctrl+C ở các console iperf server hoặc TV/PC đang phát/nhận. Chỉ gỡ tại cổng đã bật QoS.

~~~bash
# R4 sau Q1
sudo tc qdisc del dev to-r5 root
# R2 sau Q2
sudo tc qdisc del dev to-r7 root
sudo sysctl -w "net.core.wmem_max=$QOS_WMEM_OLD"
~~~

Áp lại **P0** ở R2 và R7. Kiểm tra lần cuối bằng ping ở PC1. Tắt mềm từng VM bằng “sudo poweroff” hoặc nút **Shut Down Guest** trong VMware.

Đối chiếu [kết quả đo trực tiếp đã ghi nhận](HUONG_DAN_DEMO_7_10_DIEM.md). Các bộ lệnh được đối chiếu với cấu hình và log của lab. Tổng duyệt chuỗi thao tác tay trước buổi bảo vệ.
