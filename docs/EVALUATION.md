# Evaluation

Two scripts measure **retrieval** quality: does the server find the right text? They need no LLM, no API key and no internet. They use the local `bge-m3` model only.

Run them on the server **when no PDF is being indexed**, because both jobs use all CPU cores.

## 1. Test set format (JSONL, one question per line)

```json
{"id": "q01", "question": "How are agents billed?", "gold_pages": [90], "answer_key": "Copilot Credits", "type": "factual", "doc": "exact document name from list_docs"}
```

| Field | Meaning |
|---|---|
| `gold_pages` | Page number(s) that contain the answer (PDF page index, as `get_pages` uses) |
| `answer_key` | A short phrase (3–8 words) copied **exactly** from that page |
| `type` | Free label, e.g. `factual`, `paraphrase`, `keyword`, `multi`, `arabic`, `unanswerable` |
| `doc` | Exact document name. Recommended when several documents share page numbers |

Questions with `"type": "unanswerable"` (or empty `gold_pages`) test **abstention**. See `eval/unanswerable.jsonl`.

Keep test sets made from private documents out of git: use `eval/private/` or the `*.local.jsonl` naming (both are in `.gitignore`).

## 2. Create a test set with Claude Code (one time)

Paste this into Claude Code with `docs-rag` connected. Change the document name and the counts:

```
Build a retrieval test set for my docs-rag MCP server.
1. Call list_docs. Use the document "<DOCUMENT NAME>" and note its exact name and page count.
2. Pick 25 pages spread evenly over the document (skip cover, table of contents, index and
   near-empty pages). Read each with get_pages (that page + the next one). Do NOT use search_docs.
3. Write 40 questions: 12 "factual", 12 "paraphrase" (different words than the page, as a
   customer would ask), 6 "keyword" (exact terms, limits, numbers), 4 "multi" (answer needs
   2 pages), 6 "arabic" (questions in Arabic about the English content).
4. For each: gold_pages, answer_key (3-8 words copied EXACTLY from the page), doc (exact name).
5. Save as UTF-8 JSONL to eval/private/<name>.jsonl (on the laptop) with keys id, question, gold_pages,
   answer_key, type, doc. Do not answer the questions.
```

Questions written by an LLM after reading the page tend to reuse its words. Add 10 or more **real questions** of your own as well.

Copy the test set into the repository folder on the server (`eval/private/` is ignored by git), for example from the laptop:
```
ssh USER@192.168.50.1 "mkdir -p ~/airgapped-rag-mcp/eval/private"
scp my_set.jsonl USER@192.168.50.1:~/airgapped-rag-mcp/eval/private/
```
On Windows, don't end a quoted path with `\` (write `"C:\path\my_set.jsonl"`, not `"C:\path\"`).

## 3. Quick retrieval test: `eval_retrieval.py`

```bash
cd ~/airgapped-rag-mcp
/srv/rag/venv/bin/python /srv/rag/app/eval_retrieval.py eval/private/my_set.jsonl            # whole library
/srv/rag/venv/bin/python /srv/rag/app/eval_retrieval.py eval/private/my_set.jsonl --doc NAME # one document
```
It writes `eval_report.md` and `eval_details.csv`, comparing **hybrid**, **dense** and **BM25** modes.

| Metric | Meaning |
|---|---|
| Hit@1 / 3 / 5 | A returned section matches the gold document and page |
| MRR@10 | 1 / rank of the first correct section |
| Ans@5 | The `answer_key` text is inside the top 5 sections |

## 4. Full offline evaluation: `eval_rag_offline.py`

*New in 0.1: tested on sample data so far. Please report problems in an issue.*

```bash
cd ~/airgapped-rag-mcp
/srv/rag/venv/bin/python /srv/rag/app/eval_rag_offline.py \
  eval/private/faq.jsonl:My-FAQ-Document \
  eval/private/manual.jsonl \
  eval/unanswerable.jsonl \
  --out rag_eval_v1            # add --modes hybrid for a faster run
```
The `FILE:DOC` syntax sets the document for questions that have no `doc` field.

| Metric | Meaning (Ragas-style, no LLM) |
|---|---|
| CtxPrecision@5 | Average precision of the relevant sections in the top 5 |
| CtxRecall@5 | Share of the reference sentences (the gold-page sentences that contain `answer_key`) that are found in the top 5, by exact text or by `bge-m3` similarity ≥ `--sim` (default 0.85) |
| nDCG@10 | Ranking quality of the relevant sections retrieved |
| Abstention | Top dense score for answerable vs unanswerable questions: AUROC and the best threshold |

Save each run with a new `--out` name (v1, v2…) and compare them after every change.

## Guide values (well-structured manuals)

| Metric | Good |
|---|---|
| Hit@5 | ≥ 0.85 |
| MRR@10 | ≥ 0.70 |
| CtxRecall@5 | ≥ 0.80 |
| Abstention AUROC | ≥ 0.80 |

With 30–40 questions, each score is approximate (about ±0.05).
