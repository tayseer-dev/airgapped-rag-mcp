# Troubleshooting

These problems all happened during real setups.

## Server

### The console is flooded with `pcieport … AER: … Error of this agent is reported first`
This is common on Intel N-series mini PCs. The errors are usually correctable and harmless, but they flood the console.
- Now: `sudo dmesg -n 1`
- Permanent: in `/etc/default/grub`, set `GRUB_CMDLINE_LINUX_DEFAULT="quiet pci=noaer"`, then run `sudo update-grub` and reboot.
- If the system freezes or the network drops, also add `pcie_aspm=off`.

### Forgotten password, or no `sudo`
At the GRUB menu, press `e`. On the `linux` line, change `ro quiet` to `rw quiet init=/bin/bash`, and press Ctrl+X. Then:
```bash
mount -o remount,rw /
passwd YOUR_USER            # or: useradd -m -s /bin/bash NEWUSER && passwd NEWUSER
usermod -aG sudo YOUR_USER  # only if the sudo group exists
sync; reboot -f
```
If `sudo` is not installed: `su -`, then `apt install sudo`, then `usermod -aG sudo YOUR_USER`, and log in again.

### `rag-mcp` restarts in a loop (exit code 3, "address already in use")
Another program uses the port. Check with `sudo ss -tlnp | grep :8765`. Change `MCP_PORT` in `/etc/systemd/system/rag-mcp.service`, run `sudo systemctl daemon-reload && sudo systemctl restart rag-mcp`, and update the URL on the laptop.

### Internet for setup when the server has no NetworkManager (`nmtui` not found)
- **Wi-Fi with wpa_supplicant:**
  ```bash
  sudo ip link set wlp1s0 up
  wpa_passphrase "SSID" "PASSWORD" | sudo tee /etc/wpa_supplicant/wifi.conf
  sudo wpa_supplicant -B -i wlp1s0 -c /etc/wpa_supplicant/wifi.conf
  sudo dhclient -v wlp1s0          # or: sudo dhcpcd wlp1s0
  ```
- **Or install NetworkManager once:** `sudo apt install network-manager`, then use `nmcli dev wifi connect "SSID" password "PASS"`.
- `nmcli dev wifi list` is empty, and `wlp1s0` shows `unmanaged`: the interface is listed in `/etc/network/interfaces`. Put `#` in front of its lines (including the `wpa-…` lines), then run `sudo systemctl restart NetworkManager` and `sudo nmcli dev set wlp1s0 managed yes`.
- `key-mgmt: property is missing`: a failed first try saved a broken profile. Run `sudo nmcli con delete "SSID"` and connect again.
- A setup download stops with "Temporary failure resolving": the Wi-Fi dropped (phone hotspots sleep). Reconnect, and run `sudo ./setup.sh` again. It continues where it stopped.

### No internet needed after setup
Disconnect: `sudo nmcli con down "SSID"`, then `sudo nmcli con modify "SSID" connection.autoconnect no`.

### Copying files to the server without USB
Give the cable a temporary address: `sudo ip addr add 169.254.10.1/16 dev enp2s0`. The laptop gets `169.254.x.x` automatically. Then run `scp file user@169.254.10.1:~` from the laptop. You need `openssh-server` on the server.

### SSH "Permission denied" even with the right password
Test on the server itself: `ssh user@localhost`. If that also fails, reset the password with `sudo passwd user`, and check that it is not locked (`sudo passwd -S user`). Also check the laptop keyboard language: an Arabic layout changes the characters.

### Indexing is slow, and the fans are quiet
Check: `top` (Ollama at about 400 % = 4 cores busy), `grep MHz /proc/cpuinfo` (about 2.9 GHz on an N97 = all-core maximum), `cat /sys/class/thermal/thermal_zone*/temp` (below 85000 = fine). The CPU is the limit. Low-power chips stay quiet.

### Extraction takes very long, and the log shows `RapidOCR is missing`, `Image too small to scale`, `Line cannot be recognized`
pymupdf4llm is running its own OCR. Set `RAG_USE_MARKDOWN=0` (the default) in `rag-watcher.service` and restart the service. The warnings themselves are harmless.

## Laptop (Windows)

| Problem | Fix |
|---|---|
| `ipconfig` shows `169.254.x.x` on Ethernet | Unplug the cable, wait 5 s, plug it in. Check `systemctl status dnsmasq` on the server. |
| Laptop lost internet | The Ethernet adapter must have no gateway. Check `ipconfig`. |
| `scp …: No such file or directory` with a path like `"…\Downloads\"` | Remove the last `\` before the closing quote, or write the full file name. |
| `claude` not recognized after install | Add `%USERPROFILE%\.local\bin` to the user PATH (see CLAUDE_CLIENTS.md). |
| `iex: input object cannot be bound` | Extra text was pasted after `iex`. |
| SSH drops when idle | `ssh -o ServerAliveInterval=30 user@192.168.50.1` |
| No Developer menu in the Claude app | Help → Troubleshooting → Enable Developer Mode |
| Desktop app: `docs-rag` missing | Check `node -v`, use the full path to `npx.cmd`, and check Developer → Open MCP Log File. |
| Typing commands for you with computer use | Not possible: terminals and the Run box are read-only for Claude's computer use on Windows. Run commands yourself, or use Claude Code. |

## Useful commands (server)

```bash
systemctl status rag-watcher rag-mcp --no-pager
journalctl -u rag-watcher -f
/srv/rag/venv/bin/python /srv/rag/app/status.py
/srv/rag/venv/bin/python /srv/rag/app/search_cli.py "question" -k 4
docker ps; docker stats --no-stream
free -h; uptime; df -h /
sudo shutdown now          # do not pull the power: it can damage the database
```
