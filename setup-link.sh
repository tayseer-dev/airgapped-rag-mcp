#!/usr/bin/env bash
# airgapped-rag-mcp - PART 2 (no internet needed). Sets the Ethernet port for a direct cable to the laptop:
#   server = 192.168.50.1, laptop gets 192.168.50.10-50 by DHCP with NO gateway and NO DNS,
#   so the laptop keeps its normal internet (for example Wi-Fi).
# Usage: sudo ./setup-link.sh [interface]      (default: first en*/eth* interface)
set -euo pipefail
[ "$EUID" -eq 0 ] || { echo "Run with: sudo ./setup-link.sh"; exit 1; }
HERE="$(cd "$(dirname "$0")" && pwd)"
IF="${1:-$(ip -o link show | awk -F': ' '{print $2}' | grep -E '^(en|eth)' | head -n1 || true)}"
[ -n "$IF" ] || { echo "No Ethernet interface found. Run 'ip link' and pass the name."; exit 1; }
ADDR=192.168.50.1/24   # matches config/dnsmasq-rag-link.conf

echo "Interface: $IF  ->  static $ADDR"
echo "WARNING: if $IF is your internet connection now, it will stop giving internet."
read -r -p "Continue? [y/N] " ans
[[ "$ans" =~ ^[Yy]$ ]] || exit 1

# Lines for this interface in /etc/network/interfaces make NetworkManager ignore it
# and fight with the static address, so disable them in both cases.
if [ -f /etc/network/interfaces ]; then
  sed -i -E "s/^([[:space:]]*(auto|allow-hotplug)[[:space:]]+$IF[[:space:]]*)$/# \1 # disabled by setup-link.sh/; \
             s/^([[:space:]]*iface[[:space:]]+$IF[[:space:]]+inet[[:space:]]+.*)$/# \1 # disabled by setup-link.sh/" \
         /etc/network/interfaces
fi

if systemctl is-active --quiet NetworkManager; then
  systemctl restart NetworkManager
  sleep 2
  nmcli dev set "$IF" managed yes || true
  nmcli con delete rag-link >/dev/null 2>&1 || true
  nmcli con add type ethernet ifname "$IF" con-name rag-link \
    ipv4.method manual ipv4.addresses "$ADDR" ipv4.never-default yes \
    ipv6.method disabled connection.autoconnect yes
  nmcli con up rag-link || echo "(no cable yet - it comes up when you plug it in)"
else
  cat > /etc/network/interfaces.d/rag-link <<EOT
allow-hotplug $IF
iface $IF inet static
    address $ADDR
EOT
  ifdown "$IF" >/dev/null 2>&1 || true
  ifup "$IF" || echo "(no cable yet - it comes up when you plug it in)"
fi

sed "s/__IF__/$IF/" "$HERE/config/dnsmasq-rag-link.conf" > /etc/dnsmasq.d/rag-link.conf
systemctl enable dnsmasq
systemctl restart dnsmasq
echo "Done. Plug in the cable, then from the laptop:  ping ${ADDR%/*}"
