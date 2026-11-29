# Changelog

## 0.1.0 (2026-11-29)

First release.

- Watcher for a Samba drop folder; automatic OCR for scanned PDFs (OCRmyPDF, `eng+ara`).
- Structure-aware parent/child chunking, using PDF bookmarks for section paths.
- Hybrid search: `bge-m3` dense vectors + BM25 (with Arabic normalization), fused with RRF in Qdrant.
- MCP server (streamable HTTP, port 8765) with `list_docs`, `search_docs` and `get_pages`. Supports MCP Python SDK v1 and v2.
- `setup.sh` (Debian 12/13) and `setup-link.sh` (direct cable with DHCP, no gateway).
- Offline evaluation scripts: `eval_retrieval.py` (used on real libraries) and `eval_rag_offline.py` (Ragas-style context precision and recall, abstention; tested on sample data so far).
- Tested versions: Debian 13, Python 3.13, mcp 2.3.0, qdrant-client 1.20.0, PyMuPDF 2.2, Ollama `bge-m3`.
