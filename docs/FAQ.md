# FAQ

## Scope

**Which file types are supported?**
PDF only (`.pdf`, any letter case). Convert Word, PowerPoint or Excel files to PDF first. Password-protected (encrypted) PDFs fail and move to `/srv/rag/failed`. Remove the password first.

**Does the watcher read subfolders of the inbox?**
No. Put PDFs directly in the inbox folder. The watcher processes them one at a time, in name order.

**What is the document name in Claude?**
The file name without `.pdf`. Rename files before you drop them if you want clearer names, for example `Product-X-Admin-Guide-2026`.

**How many documents and pages can it hold?**
The limit is disk space and indexing time, not the software. Qdrant handles millions of chunks. A 1,000-page PDF gives roughly 2,000–5,000 chunks, which is about 50–150 MB on disk (vectors, text and page copies; approximate).

**Can it read scanned PDFs?**
Yes. If many pages have no text layer, OCRmyPDF runs first (English + Arabic by default). OCR is slow on a small CPU: a large scanned PDF can take hours.

**Which languages work?**
`bge-m3` is multilingual: documents and questions can be in different languages (tested: Arabic questions on English documents). OCR uses `eng+ara`. To add a language, install its Tesseract pack (for example `sudo apt install tesseract-ocr-fra`) and set `RAG_OCR_LANGS=eng+ara+fra` in `rag-watcher.service`. BM25 has extra normalization for Arabic. Other languages use plain word matching.

## Claude

**Can I use it from claude.ai in a web browser?**
No. Custom connectors on claude.ai connect from Anthropic's cloud and cannot reach a private network. Use Claude Code, or the Claude desktop app with the local MCP bridge ([CLAUDE_CLIENTS.md](CLAUDE_CLIENTS.md)).

**Does Claude read the whole PDF?**
No. Claude calls `search_docs` and receives the best sections (about 6 × 2,500 characters). It can then read specific pages with `get_pages` (up to 10 pages per call).

**What data goes to Anthropic?**
The text that the tools return (search results and pages that Claude reads) becomes part of the Claude conversation, like any text that you paste into Claude. Your full PDFs, the vector database and the embedding model stay on the server.

**Which Claude plan do I need?**
Any plan that includes Claude Code or the Claude desktop app with MCP. The server itself has no costs and needs no API key.

**Can several laptops use one server?**
Yes, through a small network switch on the cable side. The server gives addresses `192.168.50.10–50`. There is no per-user login, so everyone on the cable network can search every document.

## Hardware and platform

**Does it need a GPU?**
No. Everything runs on the CPU. A GPU would make indexing much faster. The Ollama container can use an NVIDIA GPU (`docker run --gpus all …` with the NVIDIA container toolkit), but this setup is not tested.

**Does it run on a Raspberry Pi or other ARM boards?**
Not tested. Qdrant and Ollama have ARM64 images, so it may work on a Pi 5 with 8 GB RAM, but indexing will be slow.

**Does it run on Ubuntu, or in a VM?**
Not tested, but likely: `setup.sh` uses standard Debian packages that Ubuntu 22.04+ also has. In a VM, use the [other network setups](OPERATIONS.md#other-network-setups) instead of the cable.

**Can I use a different embedding model?**
Yes. Set `EMBED_MODEL` in both services, pull the model with `docker exec rag-ollama ollama pull <model>`, and index all documents again (vectors from different models can't be mixed). Use the evaluation scripts to compare quality before and after.

**Why is indexing slow?**
Embedding is CPU-bound. On a 4-core Intel N97 it reaches about 0.6–0.8 chunks/s with all cores at 100 %. That is the hardware limit, not a setting. See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) to check that the CPU runs at full speed.

## Security

**Is the MCP server protected by a password?**
No. It relies on the network: only devices on the direct cable can reach it. Use `ufw` (see the README) so that the port is closed on any other network interface.

**Is it really air-gapped?**
The server has no internet and no LAN connection, only a point-to-point cable to your laptop. Read the "About air-gapped" note in the README for what this means and does not mean.
