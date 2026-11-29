# Operations

All commands run on the server unless noted.

## Daily checks

```bash
/srv/rag/venv/bin/python /srv/rag/app/status.py      # library, queue, failed files
journalctl -u rag-watcher -f                          # live progress (Ctrl+C stops watching only)
systemctl status rag-watcher rag-mcp --no-pager
docker ps                                             # rag-qdrant and rag-ollama must be "Up"
```

From a laptop, without opening a session:
```
ssh USER@192.168.50.1 "/srv/rag/venv/bin/python /srv/rag/app/status.py"
```

## Start, stop, restart

```bash
sudo systemctl restart rag-watcher rag-mcp
sudo systemctl stop rag-watcher            # pause indexing (the current file starts again later)
sudo shutdown now                          # always shut down cleanly; pulling the power can damage the database
```
All parts start automatically at boot. If a file was being indexed during a shutdown, it starts again from the beginning after the boot.

## Update to a new version

Without internet (code changes only):
```bash
cd ~/airgapped-rag-mcp
# copy the new repository version here first (git pull, USB stick or scp)
sudo cp app/*.py /srv/rag/app/
sudo systemctl restart rag-watcher rag-mcp
```
If `requirements.txt`, the services or the setup scripts changed, connect the server to the internet once and run `sudo ./setup.sh` again. It keeps your library: it does not touch `/srv/rag/qdrant`, `pages` or `registry.json`.

Check the [CHANGELOG](../CHANGELOG.md) for changes that need a full re-index (for example a new chunking method or embedding model).

## Re-index

One document: `/srv/rag/venv/bin/python /srv/rag/app/ingest.py --force /srv/rag/processed/FILE.pdf`

Everything (for example after you change the chunk sizes or the model):
```bash
sudo systemctl stop rag-watcher
docker stop rag-qdrant
sudo rm -rf /srv/rag/qdrant/* /srv/rag/pages/* /srv/rag/registry.json
docker start rag-qdrant
mv /srv/rag/processed/*.pdf /srv/rag/inbox/
sudo systemctl start rag-watcher
```

## Backup and restore

```bash
sudo systemctl stop rag-watcher rag-mcp && docker stop rag-qdrant
sudo tar czf ~/rag-backup-$(date +%F).tgz -C /srv/rag qdrant pages registry.json processed
docker start rag-qdrant && sudo systemctl start rag-watcher rag-mcp
```
Restore on a fresh install: run `setup.sh`, stop the services and `rag-qdrant` as above, extract the archive into `/srv/rag`, and start them again. The models (`/srv/rag/ollama`) are not in the backup, because `setup.sh` downloads them again.

## Other network setups

The default is a direct cable with `setup-link.sh`. If the server is on your normal LAN or in a VM instead, it is **not air-gapped**. Then:
1. Skip `setup-link.sh`. Use the server's LAN address instead of `192.168.50.1` everywhere.
2. In `/etc/samba/smb.conf`, change `hosts allow = 192.168.50.` in the `[inbox]` share to your LAN range (for example `192.168.1.`), and run `sudo systemctl restart smbd`.
3. Restrict the MCP port to your laptop: `sudo ufw allow from <laptop-ip> to any port 8765 proto tcp`, and allow SSH (`sudo ufw allow 22/tcp`) **before** `sudo ufw enable`.

## Firewall (recommended)

```bash
sudo apt install ufw                 # needs internet once
sudo ufw allow from 192.168.50.0/24  # cable network only
sudo ufw enable
```
Run this from the cable side (SSH over `192.168.50.1`) or at the server's keyboard. If you are connected over another network when you enable it, you lock yourself out.

## Uninstall

```bash
sudo systemctl disable --now rag-watcher rag-mcp
sudo rm /etc/systemd/system/rag-watcher.service /etc/systemd/system/rag-mcp.service
sudo systemctl daemon-reload
docker rm -f rag-qdrant rag-ollama
sudo rm /etc/dnsmasq.d/rag-link.conf && sudo systemctl disable --now dnsmasq
sudo nmcli con delete rag-link 2>/dev/null; sudo rm -f /etc/network/interfaces.d/rag-link
sudoedit /etc/samba/smb.conf         # delete the "[inbox]" block at the end
sudo rm -rf /srv/rag                 # deletes the whole library: back up first
```
