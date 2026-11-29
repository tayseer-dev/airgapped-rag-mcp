"""Retrieval evaluation for the mini PC RAG.

Test set (JSONL, one question per line):
  {"id": "q01", "question": "...", "gold_pages": [12, 13],
   "answer_key": "short exact phrase from the page", "type": "factual",
   "doc": "exact document name from list_docs"}   # optional but recommended

Usage:
  /srv/rag/venv/bin/python /srv/rag/app/eval_retrieval.py TESTSET.jsonl [--modes hybrid,dense,bm25] [--doc NAME]

Metrics (per mode, on the sections returned to Claude):
  Hit@1/3/5   a returned section's page range overlaps the gold pages
  MRR@10      1 / rank of the first correct section (0 if none in top 10)
  Ans@5       the answer_key text appears inside the top-5 sections (strict)
  ms          average search time
Writes eval_report.md and eval_details.csv in the current folder.
"""
import argparse
import csv
import json
import re
import statistics
import time
from collections import defaultdict

from qdrant_client import models

import common as C
import sparse

TOP = 10


def norm(t: str) -> str:
    return re.sub(r"\W+", " ", sparse.normalize(t)).strip()


def group_by_parent(points, top: int = TOP) -> list[dict]:
    seen, out = set(), []
    for p in points:
        pid = p.payload["parent_id"]
        if pid in seen:
            continue
        seen.add(pid)
        out.append(p.payload)
        if len(out) >= top:
            break
    return out


def retrieve(question: str, mode: str, flt, dense_vec) -> list[dict]:
    client = C.qdrant()
    idx, vals = sparse.query_vector(question)
    sv = models.SparseVector(indices=idx, values=vals)
    if mode == "dense":
        res = client.query_points(C.COLLECTION, query=dense_vec, using="dense",
                                  query_filter=flt, limit=C.CANDIDATES, with_payload=True)
    elif mode == "bm25":
        if not idx:
            return []
        res = client.query_points(C.COLLECTION, query=sv, using="bm25",
                                  query_filter=flt, limit=C.CANDIDATES, with_payload=True)
    else:  # hybrid, same as the MCP server
        pre = [models.Prefetch(query=dense_vec, using="dense", limit=C.CANDIDATES, filter=flt)]
        if idx:
            pre.append(models.Prefetch(query=sv, using="bm25", limit=C.CANDIDATES, filter=flt))
        res = client.query_points(C.COLLECTION, prefetch=pre,
                                  query=models.FusionQuery(fusion=models.Fusion.RRF),
                                  limit=C.CANDIDATES, with_payload=True)
    return group_by_parent(res.points)


def overlaps(section: dict, gold: set[int], doc: str = "") -> bool:
    if doc and norm(doc) != norm(section["doc_name"]):
        return False
    return any(section["parent_page_start"] <= g <= section["parent_page_end"] for g in gold)


def score(sections: list[dict], gold: set[int], answer_key: str, doc: str = "") -> dict:
    ranks = [i + 1 for i, s in enumerate(sections) if overlaps(s, gold, doc)]
    first = ranks[0] if ranks else None
    key = norm(answer_key) if answer_key else ""
    ans5 = bool(key) and key in norm(" ".join(s["parent_text"] for s in sections[:5]))
    return {
        "hit1": first is not None and first <= 1,
        "hit3": first is not None and first <= 3,
        "hit5": first is not None and first <= 5,
        "mrr": 1.0 / first if first else 0.0,
        "ans5": ans5,
        "first_rank": first or "",
        "top_pages": "; ".join(f"{s['doc_name'][:20]} {s['parent_page_start']}-{s['parent_page_end']}" for s in sections[:5]),
    }


def summarize(rows: list[dict]) -> dict:
    n = len(rows) or 1
    return {
        "n": len(rows),
        "Hit@1": sum(r["hit1"] for r in rows) / n,
        "Hit@3": sum(r["hit3"] for r in rows) / n,
        "Hit@5": sum(r["hit5"] for r in rows) / n,
        "MRR@10": sum(r["mrr"] for r in rows) / n,
        "Ans@5": sum(r["ans5"] for r in rows) / n,
        "ms": statistics.mean(r["ms"] for r in rows) if rows else 0.0,
    }


def fmt_table(title: str, summaries: dict) -> str:
    cols = ["n", "Hit@1", "Hit@3", "Hit@5", "MRR@10", "Ans@5", "ms"]
    lines = [f"### {title}", "", "| mode | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
    for mode, s in summaries.items():
        vals = [str(s["n"])] + [f"{s[c]:.2f}" for c in cols[1:6]] + [f"{s['ms']:.0f}"]
        lines.append(f"| {mode} | " + " | ".join(vals) + " |")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("testset")
    ap.add_argument("--modes", default="hybrid,dense,bm25")
    ap.add_argument("--doc", default="", help="limit search to one document (default: whole library)")
    a = ap.parse_args()

    qs = [json.loads(l) for l in open(a.testset, encoding="utf-8") if l.strip()]
    modes = [m.strip() for m in a.modes.split(",") if m.strip()]
    flt = None
    if a.doc:
        names = [e["doc_name"] for e in C.resolve_docs(a.doc)]
        flt = models.Filter(must=[models.FieldCondition(key="doc_name", match=models.MatchAny(any=names))])

    details, by_mode = [], defaultdict(list)
    for i, q in enumerate(qs, 1):
        t0 = time.time()
        dense_vec = C.embed([q["question"]])[0]
        embed_ms = (time.time() - t0) * 1000
        gold = set(int(p) for p in q["gold_pages"])
        for mode in modes:
            t1 = time.time()
            secs = retrieve(q["question"], mode, flt, dense_vec)
            ms = embed_ms * (mode != "bm25") + (time.time() - t1) * 1000
            r = {"id": q.get("id", i), "type": q.get("type", ""), "mode": mode,
                 "question": q["question"], "gold_pages": ",".join(map(str, sorted(gold))),
                 "ms": ms, **score(secs, gold, q.get("answer_key", ""), q.get("doc", ""))}
            details.append(r)
            by_mode[mode].append(r)
        print(f"[{i}/{len(qs)}] {q['question'][:70]}", flush=True)

    parts = ["# Retrieval evaluation", "", f"Test set: `{a.testset}` ({len(qs)} questions)", "",
             fmt_table("Overall", {m: summarize(by_mode[m]) for m in modes})]
    types = sorted({r["type"] for r in details if r["type"]})
    for t in types:
        parts += ["", fmt_table(f"Type: {t}", {m: summarize([r for r in by_mode[m] if r["type"] == t]) for m in modes})]
    misses = [r for r in by_mode[modes[0]] if not r["hit5"]]
    parts += ["", f"### Misses for `{modes[0]}` (not in top 5)", ""]
    parts += [f"- **{r['id']}** ({r['type']}) gold p.{r['gold_pages']} | got {r['top_pages'] or 'nothing'} | {r['question']}"
              for r in misses] or ["- none"]
    report = "\n".join(parts) + "\n"
    open("eval_report.md", "w", encoding="utf-8").write(report)
    with open("eval_details.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(details[0].keys()))
        w.writeheader()
        w.writerows(details)
    print("\n" + report)
    print("Saved: eval_report.md, eval_details.csv")


if __name__ == "__main__":
    main()
