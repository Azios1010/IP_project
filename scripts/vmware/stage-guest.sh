#!/bin/sh
# Invoked with sudo by baseline.py. The package bundle has no network dependency.
set -eu
work=$(mktemp -d /tmp/ipnet-baseline.XXXXXX)
trap 'rm -rf "$work"' EXIT
tar -xzf "$1" -C "$work"
backup=/var/backups/ipnet-baseline
install -d -m 700 "$backup" "$backup/netplan"

if [ -f /etc/systemd/system/it4651-bgp-origin.service ]; then
    cp -np /etc/systemd/system/it4651-bgp-origin.service "$backup/"
    systemctl disable --now it4651-bgp-origin.service
    if ip link show it4651-bgp >/dev/null 2>&1; then
        ip link delete it4651-bgp
    fi
fi

install -d "$work/debs"
if [ -f "$work/packages.tar.gz" ]; then
    tar -xzf "$work/packages.tar.gz" -C "$work/debs"
fi
set --
for deb in "$work"/debs/*.deb; do
    [ -f "$deb" ] || continue
    package=$(dpkg-deb -f "$deb" Package)
    if [ ! -f "$work/etc/frr/frr.conf" ]; then
        case "$package" in frr|libyang*|libc-ares*) continue ;; esac
    fi
    if ! dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null | grep -qx installed; then
        set -- "$@" "$deb"
    fi
done
if [ "$#" -gt 0 ]; then
    DEBIAN_FRONTEND=noninteractive dpkg -i "$@"
fi
if [ -f "$work/etc/frr/frr.conf" ]; then
    vtysh -C -f "$work/etc/frr/frr.conf"
elif systemctl cat frr.service >/dev/null 2>&1; then
    systemctl disable --now frr
fi

nft -c -f "$work/etc/nftables.conf"
for path in /etc/hostname /etc/hosts /etc/nftables.conf /etc/sysctl.d/90-ipnet.conf /etc/frr/daemons /etc/frr/frr.conf; do
    if [ -f "$path" ]; then
        cp -np "$path" "$backup/$(basename "$path")"
    fi
done
for file in /etc/netplan/*.yaml; do
    [ -f "$file" ] || continue
    case "$file" in
        /etc/netplan/50-ipnet.yaml) continue ;;
    esac
    cp -np "$file" "$backup/netplan/"
    mv -f "$file" "$file.ipnet-disabled"
done
[ ! -f /etc/netplan/50-ipnet.yaml ] || cp -np /etc/netplan/50-ipnet.yaml "$backup/netplan/"
install -m 600 "$work/etc/netplan/50-ipnet.yaml" /etc/netplan/50-ipnet.yaml
netplan generate
touch /etc/cloud/cloud-init.disabled
printf '%s\n' "$IPNET_NODE" >/etc/hostname
if grep -q '^127\.0\.1\.1[[:space:]]' /etc/hosts; then
    sed -i "s/^127\.0\.1\.1[[:space:]].*/127.0.1.1 $IPNET_NODE/" /etc/hosts
else
    printf '127.0.1.1 %s\n' "$IPNET_NODE" >>/etc/hosts
fi
install -m 644 "$work/etc/sysctl.d/90-ipnet.conf" /etc/sysctl.d/90-ipnet.conf
install -m 644 "$work/etc/nftables.conf" /etc/nftables.conf
systemctl enable nftables
if [ -f /etc/systemd/system/ipnet-hostssh.service ]; then
    systemctl disable ipnet-hostssh.service
    mv /etc/systemd/system/ipnet-hostssh.service "$backup/"
    if [ -f /etc/ipnet-hostssh.nft ]; then mv /etc/ipnet-hostssh.nft "$backup/"; fi
    systemctl daemon-reload
fi
if [ -f "$work/etc/frr/frr.conf" ]; then
    install -m 640 -o frr -g frr "$work/etc/frr/frr.conf" /etc/frr/frr.conf
    install -m 640 -o frr -g frr "$work/etc/frr/daemons" /etc/frr/daemons
    systemctl enable frr
fi
printf '%s\n' 'Cau hinh da luu va kiem tra; can khoi dong lai guest.'
