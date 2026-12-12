<p align="center">
  <img src="docs/images/logo.png" width="140" alt="airgapped-rag-mcp logo">
</p>

<h1 align="center">airgapped-rag-mcp</h1>

<p align="center">
  <b>A secure, private PDF library for Claude, on a separate offline device.</b><br>
  Search thousands of PDF pages from Claude with document and page citations. No cloud upload, no paid vector database,<br>
  and no load on your work laptop. Built for workplaces with strict data governance.
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-16A34A" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/MCP-compatible-0F766E" alt="MCP compatible">
  <img src="https://img.shields.io/badge/Claude-Code%20%C2%B7%20Desktop-D97757?logo=anthropic&logoColor=white" alt="Claude Code and Desktop">
  <img src="https://img.shields.io/badge/Debian-12%20%7C%2013-A81D33?logo=debian&logoColor=white" alt="Debian 12 or 13">
  <img src="https://img.shields.io/badge/offline-air--gapped-B91C1C" alt="Offline, air-gapped">
  <img src="https://img.shields.io/badge/search-bge--m3%20%2B%20BM25-2563EB" alt="Hybrid search: bge-m3 + BM25">
  <a href="https://github.com/tayseer-dev/airgapped-rag-mcp/actions/workflows/ci.yml"><img src="https://github.com/tayseer-dev/airgapped-rag-mcp/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://glama.ai/mcp/servers/tayseer-dev/airgapped-rag-mcp"><img src="https://img.shields.io/badge/Glama-MCP%20server-6D28D9" alt="Listed on Glama MCP servers"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="docs/ARCHITECTURE.md">How it works</a> ·
  <a href="docs/CLAUDE_CLIENTS.md">Connect Claude</a> ·
  <a href="docs/EVALUATION.md">Evaluation</a> ·
  <a href="docs/FAQ.md">FAQ</a> ·
  <a href="docs/TROUBLESHOOTING.md">Troubleshooting</a>
</p>

<p align="center">
  <img src="docs/images/architecture.gif" width="900" alt="How it works: drop a PDF, the offline server indexes it, Claude searches it over MCP">
</p>
<p align="center">
  <sub>Still image: <a href="docs/images/architecture.png">architecture.png</a></sub>
</p>

## Why

- **Secure by design.** The server has no internet and no connection to your company network. Only you can reach it, over a direct Ethernet cable from your laptop. Your full documents, the vector database and the AI model never leave the server.
- **For strict data-governance rules.** Made for workplaces that don't allow uploading documents to cloud services or connecting to online databases. You still get grounded, cited answers from a large library of manuals, standards, contracts or tender documents. Note: the passages that Claude retrieves for a question become part of your Claude conversation, so check that your policy allows this.
- **No paid vector database.** Everything is free and open source: Qdrant, Ollama + `bge-m3`, BM25 hybrid search, PyMuPDF, OCRmyPDF. No subscriptions and no API keys.
- **No load on your work PC.** The heavy work (text extraction, OCR, embedding) runs on the separate device. Drop large PDFs before you leave, and they are indexed overnight. Your laptop only sends the search query.
- **Built for big PDFs.** 1,000+ page documents, automatic OCR for scans, and section-aware chunking. Claude gets the document name and page numbers for every result.

**Status:** v0.1. Tested end to end on one setup (Intel N97 mini PC, Debian 13, Windows laptop with Claude Code). The Claude desktop app uses the same MCP endpoint through a local bridge. Reports from other setups are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).

> **About "air-gapped":** the server has no internet connection and no connection to your company or home network. It has one link: a point-to-point Ethernet cable to your laptop, which may itself be online. If you need a strict air gap (no link at all), copy PDFs in with removable media and use Claude elsewhere; that setup is out of scope here.

## Components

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

- **Server:** a mini PC, home server, old laptop or any x86-64 machine with **Debian 12 or 13**, **8 GB RAM or more** (12–16 GB recommended) and an SSD with **20 GB free** (software and model about 8 GB, plus roughly 50–150 MB per 1,000 indexed pages). Tested on an Intel N97 with 12 GB RAM. Tested software versions: see the [CHANGELOG](CHANGELOG.md).
- **Laptop:** Windows, macOS or Linux with an Ethernet port (or a USB Ethernet adapter), and Claude Code or the Claude desktop app. No admin rights are needed on Windows.
- **A normal Ethernet cable** between the two. Modern network ports don't need a crossover cable.
- **Internet on the server for setup only** (about 2–3 GB of downloads). After setup, disconnect it: everything works offline.
- Check your IT policy before you connect a second network adapter to a work laptop, or store work documents on a personal device.

## Quick start

### 1. Server: install (needs internet)

Get the repository onto the server, with git (minimal Debian installs don't include it):
```bash
sudo apt install -y git
git clone https://github.com/tayseer-dev/airgapped-rag-mcp.git
cd airgapped-rag-mcp
sudo ./setup.sh
```
Or download the ZIP from GitHub and copy it with a USB stick or `scp`. If the server has no network yet, see [TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) ("Internet for setup").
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

- **Add a document:** drop the PDF into `R:\` (or the `inbox` share on macOS / Linux). **PDF only**, directly in the folder (not in subfolders). Files are indexed one at a time. The file name becomes the document name. When it is done, it moves to `/srv/rag/processed`. On failure, it moves to `/srv/rag/failed`, with an `.error.txt` file.
- **Update a document:** drop the new version with the **same file name**. The old version is replaced.
- **Delete:** `/srv/rag/venv/bin/python /srv/rag/app/ingest.py --delete "File name without .pdf"`
- **Status:** `/srv/rag/venv/bin/python /srv/rag/app/status.py`
- **Progress:** `journalctl -u rag-watcher -f` (Ctrl+C stops watching; indexing continues)
- **Ask Claude:** *"Search my docs: what are the licensing requirements for feature X? Cite the pages."*

Update, backup, re-index, firewall, other network setups and uninstall: [docs/OPERATIONS.md](docs/OPERATIONS.md).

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

## Security and privacy

- **Documents stay on the server.** The text that Claude retrieves (search results and pages it reads) becomes part of your Claude conversation, like text that you paste into Claude.
- Qdrant and Ollama listen on `127.0.0.1` only. Samba accepts only `192.168.50.x`.
- **The MCP server has no login.** Anyone who can reach port 8765 can search all documents. Keep the server on the direct cable only, and turn on the firewall: see [docs/OPERATIONS.md](docs/OPERATIONS.md#firewall-recommended). Enable it from the cable side, or you can lock yourself out.
- After setup, disconnect the server from Wi-Fi / LAN, so that the cable is its only link.
- Do not expose the server to the internet (for example with ngrok). Claude.ai custom connectors connect from Anthropic's cloud and cannot reach a private network. Use Claude Code or the Claude desktop app instead.
- Report security problems privately: see [SECURITY.md](SECURITY.md).

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): pipeline, chunking and search design, and the design decisions
- [docs/CLAUDE_CLIENTS.md](docs/CLAUDE_CLIENTS.md): Claude Code and Claude desktop app setup (Windows without admin rights, macOS, Linux)
- [docs/EVALUATION.md](docs/EVALUATION.md): how to measure retrieval quality, and how to build test sets
- [docs/OPERATIONS.md](docs/OPERATIONS.md): status, update, re-index, backup, firewall, other networks, uninstall
- [docs/FAQ.md](docs/FAQ.md): supported files, languages, Claude plans, GPU, ARM, data flow
- [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md): the problems found during real setups, with fixes
- [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md)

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
docs/images/             logo, architecture diagram (GIF + PNG) and the scripts that draw them
docs/*.md                architecture, Claude clients, operations, evaluation, FAQ, troubleshooting
.github/                 CI workflow, issue and pull request templates
CONTRIBUTING.md, SECURITY.md, CHANGELOG.md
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
