#!/usr/bin/env bash
# airgapped-rag-mcp - PART 1 (needs internet). Run on the server:  sudo ./setup.sh
# Installs packages, Qdrant + Ollama containers, the embedding model, the Python env,
# the systemd services and the Samba drop folder. Safe to run again.
set -euo pipefail
[ "$EUID" -eq 0 ] || { echo "Run with: sudo ./setup.sh"; exit 1; }
RAG_USER="${SUDO_USER:-}"
if [ -z "$RAG_USER" ] || [ "$RAG_USER" = "root" ]; then
  echo "Run with sudo from your normal user account (not as root)."; exit 1
fi
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT=/srv/rag
MODEL="${EMBED_MODEL:-bge-m3}"

echo "== [1/7] Debian packages"
apt-get update
apt-get install -y python3-venv python3-pip ocrmypdf tesseract-ocr tesseract-ocr-eng \
  tesseract-ocr-ara samba dnsmasq docker.io curl
usermod -aG docker "$RAG_USER"
# dnsmasq is configured later by setup-link.sh. Keep it off and away from local DNS.
systemctl disable --now dnsmasq || true
grep -q '^DNSMASQ_EXCEPT=' /etc/default/dnsmasq 2>/dev/null || echo 'DNSMASQ_EXCEPT="lo"' >> /etc/default/dnsmasq

echo "== [2/7] Folders"
mkdir -p $ROOT/{inbox,processed,failed,pages,qdrant,ollama,app}
cp "$HERE"/app/*.py $ROOT/app/
chown "$RAG_USER:$RAG_USER" $ROOT
chown -R "$RAG_USER:$RAG_USER" $ROOT/{inbox,processed,failed,pages,app}

echo "== [3/7] Containers: Qdrant + Ollama (listen on 127.0.0.1 only)"
systemctl enable --now docker
docker rm -f rag-qdrant rag-ollama >/dev/null 2>&1 || true
docker run -d --name rag-qdrant --restart unless-stopped \
  -p 127.0.0.1:6333:6333 -v $ROOT/qdrant:/qdrant/storage qdrant/qdrant:latest
docker run -d --name rag-ollama --restart unless-stopped \
  -p 127.0.0.1:11434:11434 -e OLLAMA_KEEP_ALIVE=24h \
  -v $ROOT/ollama:/root/.ollama ollama/ollama:latest

echo "== [4/7] Embedding model: $MODEL"
for _ in $(seq 1 30); do curl -sf http://127.0.0.1:11434/api/tags >/dev/null && break; sleep 2; done
docker exec rag-ollama ollama pull "$MODEL"

echo "== [5/7] Python environment"
python3 -m venv $ROOT/venv
$ROOT/venv/bin/pip install --upgrade pip
$ROOT/venv/bin/pip install -r "$HERE/requirements.txt"
chown -R "$RAG_USER:$RAG_USER" $ROOT/venv

echo "== [6/7] Services"
for u in rag-watcher rag-mcp; do
  sed "s/__RAG_USER__/$RAG_USER/g" "$HERE/systemd/$u.service" > /etc/systemd/system/$u.service
done
systemctl daemon-reload
systemctl enable --now rag-watcher rag-mcp

echo "== [7/7] Samba share 'inbox'"
if ! grep -q '^\[inbox\]' /etc/samba/smb.conf; then
  sed "s/__RAG_USER__/$RAG_USER/g" "$HERE/config/smb-inbox.conf" >> /etc/samba/smb.conf
fi
systemctl restart smbd
echo "Set a Samba password for user '$RAG_USER' (you type it on the laptop when you map the drive):"
smbpasswd -a "$RAG_USER"

echo
echo "Part 1 done. Check:  systemctl status rag-watcher rag-mcp --no-pager"
echo "If rag-mcp restarts in a loop, port 8765 is in use: see docs/TROUBLESHOOTING.md"
echo "Next: sudo ./setup-link.sh <ethernet-interface>"
