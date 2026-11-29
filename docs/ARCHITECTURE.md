# Architecture

## Ingestion pipeline

```
PDF in /srv/rag/inbox
  │  watcher.py: waits until the file stops changing (upload finished)
  ▼
SHA-256 ──► already indexed? ──yes──► skip
  │ no
  ▼
Scanned? (≥ 30 % of sampled pages have no text) ──yes──► OCRmyPDF (eng+ara)
  │
  ▼
Text per page (PyMuPDF plain text, or pymupdf4llm Markdown when RAG_USE_MARKDOWN=1)
  + section path per page from the PDF bookmarks (outline)
  ▼
Units: heading / paragraph / table (each knows its page)
  ▼
PARENTS (≈ 2,500 chars, never cross a heading)  ── stored in the payload, returned to Claude
  ▼
CHILDREN (≈ 700 chars, sentence-aligned, 1-sentence overlap; tables split by rows with header)
  ▼
Each child + header "Document: … / Section: A > B"
  ├─► dense vector: Ollama bge-m3 (1024 dims)
  └─► sparse vector: BM25 term weights (Qdrant applies IDF)
  ▼
Qdrant collection "library" (+ page text in /srv/rag/pages/<sha>.jsonl, registry in /srv/rag/registry.json)
```

## Query path

```
search_docs(query)
  ├─ dense:  bge-m3(query) → top 40 children
  ├─ sparse: BM25(query)   → top 40 children
  └─ Reciprocal Rank Fusion → best child per parent → top 6 parents
Claude gets: document, page range, section path, matching sentence, full parent text
```

## Design decisions

| Decision | Reason |
|---|---|
| **Parent/child (small-to-big)** | Small children match precisely. Large parents give Claude enough context. |
| **Headings as hard boundaries** | One chunk never mixes two topics. Section paths make good context headers. |
| **Context header on each child** | A cheap substitute for LLM-written context per chunk ("contextual retrieval"), which is far too slow on a CPU-only mini PC. |
| **Hybrid dense + BM25** | Dense finds paraphrases and cross-language matches (Arabic question, English text). BM25 finds exact codes and terms. In evaluation, hybrid beat each one alone. |
| **bge-m3** | Strong multilingual model, runs on CPU through Ollama, handles long input. |
| **Plain text as default** | pymupdf4llm 2.x runs its own OCR on image-heavy pages. That made extraction of a large manual take more than 30 minutes. Plain text + PDF bookmarks is fast and keeps section names. |
| **BM25 with Arabic normalization** | Removes diacritics and tatweel, unifies alef / ya / ta marbuta forms, strips the ال prefix. Keeps codes like `SC-200` whole and split. |
| **Registry by SHA-256** | The same file is not indexed twice. A new version with the same name replaces the old one. |
| **No LLM on the server** | Generation is Claude's job. The server only retrieves, which keeps it fast and cheap. |

## Methods not used (on CPU-only hardware)

| Method | Reason |
|---|---|
| Semantic chunking (embed every sentence) | About 5–10× more embedding work, small gain on structured manuals |
| LLM contextual retrieval | A local LLM on a 4-core CPU would need days per large manual |
| Late chunking | Needs token-level embeddings, which Ollama does not provide |
| Cross-encoder reranker | Possible later (e.g. `bge-reranker-v2-m3`), but adds several seconds per search |

## Data on disk

| Path | Content |
|---|---|
| `/srv/rag/inbox`, `processed`, `failed` | PDFs by state |
| `/srv/rag/registry.json` | One entry per indexed file |
| `/srv/rag/pages/<sha>.jsonl` | Page text, for `get_pages` |
| `/srv/rag/qdrant` | Qdrant storage |
| `/srv/rag/ollama` | Ollama models |

Back up `/srv/rag` (except `ollama`) to keep the library.

## Ideas for later

- Document routing: a catalog of section titles, plus `find_sections` / `doc_outline` tools, so that Claude first picks the right document and section in a large library.
- Abstention: use the top dense score to tell Claude "no reliable match" (see `eval_rag_offline.py`).
- Faster embedding: a quantized `bge-m3`, or embedding public documents on a GPU machine and importing the vectors.
