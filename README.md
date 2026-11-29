# airgapped-rag-mcp

An **air-gapped, self-hosted RAG server for Claude**. Index large PDFs on a separate offline device (a mini PC, a home server, an old laptop) and search them from Claude through **MCP**.

- **Separate device, no internet.** After setup, the server needs no internet. It is reachable only over a **direct Ethernet cable** from your laptop. Documents, vectors and models never leave it. Only the search results that Claude reads go to your laptop, and from there to Claude.
- **Large documents.** Drop PDFs (1,000+ pages is fine) into a shared folder from your laptop. The server extracts the text (with OCR for scans), chunks it, embeds it and stores it in a local vector database.
- **Cited answers.** Claude (Claude Code or the Claude desktop app) searches the library and gets **document names and page numbers**.
- **Free and open source:** Qdrant, Ollama + `bge-m3`, BM25 hybrid search, PyMuPDF, OCRmyPDF. No cloud services and no API keys.

> **About "air-gapped":** the server has no internet connection and no connection to your company or home network. It has one link: a point-to-point Ethernet cable to your laptop, which may itself be online. If you need a strict air gap (no link at all), copy PDFs in with removable media and use Claude elsewhere; that setup is out of scope here.

![How airgapped-rag-mcp works: drop a PDF, the offline server indexes it, Claude searches it over MCP](docs/images/architecture.gif)

<sub>Still image: [docs/images/architecture.png](docs/images/architecture.png). Regenerate: `python docs/images/make_diagram.py docs/images --frames` (needs Pillow and the Inter font), then build the GIF from `docs/images/frames/` with ffmpeg (see the script header).</sub>

| Part | Tool |
|---|---|
| Vector database | Qdrant (Docker, listens on 127.0.0.1 only) |
| Embeddings | Ollama + `bge-m3` (multilingual: tested with English and Arabic) |
| PDF text | PyMuPDF (plain text + PDF bookmarks). Optional: pymupdf4llm Markdown |
| Scanned PDFs | OCRmyPDF + Tesseract `eng+ara` (automatic) |
| Chunking | Structure-aware parent/child chunks ([docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)) |
| Search | Hybrid: dense `bge-m3` + BM25, fused with RRF |
| Claude access | MCP server, streamable HTTP, port 8765 |
| Upload | Samba share `inbox` |

## Requirements

- **Server:** a mini PC, home server, old laptop or any x86-64 machine with **Debian 12 or 13**, **8 GB RAM or more** (12–16 GB recommended) and an SSD. Tested on an Intel N97 with 12 GB RAM.
- **Laptop:** Windows, macOS or Linux with an Ethernet port (or a USB Ethernet adapter), and Claude Code or the Claude desktop app.
- **Internet on the server for setup only** (about 2–3 GB of downloads). After setup, disconnect it: everything works offline.
- Check your IT policy before you connect a second network adapter to a work laptop, or store work documents on a personal device.

## Quick start

### 1. Server: install (needs internet)

Copy this repository to the server (`git clone`, or a USB stick), then:
```bash
cd airgapped-rag-mcp
sudo ./setup.sh
```
At the end, the script asks for a **Samba password**.

Check:
```bash
systemctl status rag-watcher rag-mcp --no-pager      # both must be "active (running)"
```

### 2. Server: cable link to the laptop (no internet needed)

```bash
ip link                          # find the Ethernet name, e.g. enp2s0 (not wlp...)
sudo ./setup-link.sh enp2s0
```
The server gets `192.168.50.1`. The laptop gets `192.168.50.10–50` automatically, with **no gateway**, so its internet stays on Wi-Fi. You do not need admin rights on the laptop.

### 3. Laptop

1. Connect the cable. Check: `ipconfig` (Windows) shows `192.168.50.x` on Ethernet, and `ping 192.168.50.1` works.
2. Map the drop folder: run `clients\map-inbox.bat` (Windows), or connect to `smb://192.168.50.1/inbox` (macOS / Linux).
3. Connect Claude. See [docs/CLAUDE_CLIENTS.md](docs/CLAUDE_CLIENTS.md). Short version for **Claude Code**:
   ```
   claude mcp add --scope user --transport http docs-rag http://192.168.50.1:8765/mcp
   ```
   In Claude Code, `/mcp` must show `docs-rag` as connected with 3 tools.
   The line "SDK auth failed … 404" is harmless: the server has no login.

### 4. Use it

- **Add a document:** drop the PDF into `R:\`. When it is done, it moves to `/srv/rag/processed`. On failure, it moves to `/srv/rag/failed`, with an `.error.txt` file.
- **Update a document:** drop the new version with the **same file name**. The old version is replaced.
- **Delete:** `/srv/rag/venv/bin/python /srv/rag/app/ingest.py --delete "File name without .pdf"`
- **Status:** `/srv/rag/venv/bin/python /srv/rag/app/status.py`
- **Progress:** `journalctl -u rag-watcher -f` (Ctrl+C stops watching; indexing continues)
- **Ask Claude:** *"Search my docs: what are the licensing requirements for feature X? Cite the pages."*

## MCP tools

| Tool | Purpose |
|---|---|
| `list_docs()` | Lists the indexed documents with page and section counts |
| `search_docs(query, doc_name="", must_contain="", top_k=6)` | Hybrid search. Returns the best sections with document, pages, section path and the matching sentence. `must_contain` forces exact words (codes, SKUs, clause numbers). |
| `get_pages(doc_name, start_page, end_page)` | Full text of up to 10 pages, to read the context around a hit |

## Speed (Intel N97, 4 cores, CPU only)

| Step | Speed |
|---|---|
| Embedding | about 0.6–0.8 chunks/s. A 1,000-page PDF takes about 1–3 hours, depending on how dense the text is. |
| Text extraction (plain mode) | minutes |
| OCR of scanned pages | slow (hours for a large scanned PDF) |
| Search | about 0.2–1 s |

Indexing uses all CPU cores. Drop large PDFs before you leave for the night. Indexing continues while the laptop is off.

## Evaluation

The repo includes 2 offline evaluation scripts (no LLM, no API key). See [docs/EVALUATION.md](docs/EVALUATION.md).

Tested with large PDFs of **1,000+ pages** (the largest about 2,600 pages), with questions in English and Arabic. Example results (hybrid mode):

| Test | Hit@5 | MRR@10 |
|---|---|---|
| Short document (about 40 pages), 30 questions | 0.97 | 0.87 |
| Large document (2,500+ pages), 40 questions | 0.80 | 0.66 |

Run the same tests on your own documents: results depend on the documents and the questions.

## Configuration

The services read environment variables. Edit them in `/etc/systemd/system/rag-*.service`, then run `sudo systemctl daemon-reload && sudo systemctl restart rag-watcher rag-mcp`.

| Variable | Default | Meaning |
|---|---|---|
| `RAG_PARENT_CHARS` | 2500 | Section text that Claude reads |
| `RAG_CHILD_CHARS` | 700 | Text that is embedded and matched |
| `RAG_CHILD_OVERLAP_SENTENCES` | 1 | Overlap between children |
| `RAG_USE_MARKDOWN` | 0 | 1 = pymupdf4llm Markdown (better headings and tables, much slower on image-heavy PDFs) |
| `RAG_OCR_LANGS` | `eng+ara` | Tesseract languages for scanned PDFs |
| `EMBED_MODEL` | `bge-m3` | Ollama embedding model. **Set it in both services. If you change it, index everything again.** |
| `MCP_PORT` | 8765 | MCP server port (rag-mcp service) |
| `RAG_CANDIDATES` | 40 | Candidates per retriever before fusion |

If you change a chunk size, index the documents again: `ingest.py --force FILE.pdf`.

## Security

- Qdrant and Ollama listen on `127.0.0.1` only.
- Samba accepts only `192.168.50.x`.
- **The MCP server has no login.** Allow port 8765 only from the cable network:
  ```bash
  sudo apt install ufw
  sudo ufw allow from 192.168.50.0/24
  sudo ufw enable
  ```
- After setup, disconnect the server from Wi-Fi / LAN so the cable is its only link (see TROUBLESHOOTING: "No internet needed after setup").
- Do not expose the server to the internet (for example with ngrok). Claude.ai custom connectors connect from Anthropic's cloud and cannot reach a private network. Use Claude Code or the Claude desktop app instead.

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): pipeline, chunking and search design, and the design decisions
- [docs/CLAUDE_CLIENTS.md](docs/CLAUDE_CLIENTS.md): Claude Code and Claude desktop app setup (Windows without admin rights)
- [docs/EVALUATION.md](docs/EVALUATION.md): how to measure retrieval quality, and how to build test sets
- [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md): the problems found during real setups, with fixes

## Repository layout

```
setup.sh                 Part 1: install everything (internet)
setup-link.sh            Part 2: cable network + DHCP for the laptop
requirements.txt
app/common.py            settings, Qdrant / Ollama helpers, hybrid search
app/chunking.py          extraction and parent/child chunking
app/sparse.py            BM25 sparse vectors (English + Arabic normalization)
app/ingest.py            OCR check, embedding, upload to Qdrant (CLI too)
app/watcher.py           watches /srv/rag/inbox
app/mcp_server.py        MCP tools for Claude (MCP Python SDK v1 and v2)
app/search_cli.py        test a search in the terminal
app/status.py            library and queue status
app/eval_retrieval.py    retrieval evaluation (Hit@k, MRR, dense vs BM25 vs hybrid)
app/eval_rag_offline.py  offline Ragas-style evaluation (precision, recall, abstention)
systemd/                 background services
config/                  Samba and dnsmasq templates
clients/                 laptop files (Claude Desktop config, drive mapping, Node.js installer)
eval/unanswerable.jsonl  sample questions with no answer in the library
tests/                   unit tests (pytest)
```

## Third-party licenses

This repository contains only its own code, under the MIT license. It installs and uses these components, each under its own license:

| Component | License | Note |
|---|---|---|
| **PyMuPDF**, **pymupdf4llm** | **AGPL-3.0** (or a commercial license from Artifex) | See below |
| Qdrant, qdrant-client | Apache-2.0 | |
| Ollama | MIT | |
| `bge-m3` embedding model | MIT | |
| OCRmyPDF | MPL-2.0 | |
| Tesseract OCR | Apache-2.0 | |
| MCP Python SDK | MIT | |
| requests | Apache-2.0 | |
| Docker Engine | Apache-2.0 | |
| Samba, dnsmasq | GPL | Standard Debian packages |

**About AGPL-3.0 (PyMuPDF):** personal and internal use is fine. If you **redistribute** a product that includes PyMuPDF, or **offer it as a network service to other people**, you must comply with the AGPL (for example, by publishing your source code) or buy a commercial license from Artifex. This is general information, not legal advice: check the license texts for your own use case.

## License

MIT. See [LICENSE](LICENSE).
