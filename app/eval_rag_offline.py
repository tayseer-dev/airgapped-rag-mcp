"""Offline RAG retrieval evaluation (no LLM, no internet, no API key).

Ragas-style metrics computed with the local bge-m3 model instead of an LLM judge:
  Hit@1/5, MRR@10      first correct section (document + page match)
  CtxPrecision@5       Ragas "context precision" (average precision of relevant sections in top 5)
  CtxRecall@5          share of the reference sentences that are found in the top 5 sections
                       (exact text match, or cosine similarity >= --sim with a retrieved sentence)
  nDCG@10              ranking quality of the relevant sections that were retrieved
  Abstention           for questions of type "unanswerable": can a score threshold tell them apart?

Reference sentences = sentences on the gold pages that contain the answer_key
(or, if none contain it, the 2 sentences most similar to the answer_key).

Usage:
  python eval_rag_offline.py SET1.jsonl[:DEFAULT_DOC] [SET2.jsonl[:DEFAULT_DOC] ...]
         [--modes hybrid,dense,bm25] [--sim 0.85] [--out NAME]
  DEFAULT_DOC fills the "doc" field for questions that have none.
Writes NAME_report.md and NAME_details.csv (default NAME = rag_eval).
"""
import argparse
import csv
import json
import math
import statistics
import time
from collections import defaultdict

from qdrant_client import models

import common as C
from chunking import sentences
from eval_retrieval import norm, overlaps, retrieve

_cache: dict[str, list[float]] = {}


def emb(texts: list[str]) -> list[list[float]]:
    todo = [t for t in dict.fromkeys(texts) if t not in _cache]
    for i in range(0, len(todo), 32):
        for t, v in zip(todo[i:i + 32], C.embed(todo[i:i + 32])):
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            _cache[t] = [x / n for x in v]
    return [_cache[t] for t in texts]


def cos(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def sents(text: str) -> list[str]:
    out = []
    for par in text.split("\n\n"):
        out.extend(s.strip() for s in sentences(par) if len(s.strip()) > 15)
    return out


def reference_sentences(q: dict) -> list[str]:
    doc = q.get("doc", "")
    entries = [e for e in C.load_registry().values() if not doc or norm(e["doc_name"]) == norm(doc)]
    gold = sorted(int(p) for p in q.get("gold_pages", []))
    if not entries or not gold:
        return []
    pages = []
    for e in entries:
        pages += C.read_pages(e, gold[0], gold[-1])
    cand = [s for p in pages if p["page"] in gold for s in sents(p["text"])]
    key = norm(q.get("answer_key", ""))
    hits = [s for s in cand if key and key in norm(s)]
    if hits or not cand or not key:
        return hits[:3]
    kv = emb([q["answer_key"]])[0]
    return sorted(cand, key=lambda s: -cos(kv, emb([s])[0]))[:2]


def dense_top_score(question: str) -> float:
    res = C.qdrant().query_points(C.COLLECTION, query=emb([question])[0], using="dense", limit=1)
    return res.points[0].score if res.points else 0.0


def evaluate(q: dict, mode: str, sim: float) -> dict:
    t0 = time.time()
    secs = retrieve(q["question"], mode, None, C.embed([q["question"]])[0])
    ms = (time.time() - t0) * 1000
    gold = set(int(p) for p in q.get("gold_pages", []))
    key = norm(q.get("answer_key", ""))
    doc = q.get("doc", "")
    rel = [bool(gold) and (overlaps(s, gold, doc) or (key and key in norm(s["parent_text"]))) for s in secs[:10]]

    first = next((i + 1 for i, r in enumerate(rel) if r), None)
    top5 = rel[:5]
    n_rel5 = sum(top5)
    ap5 = sum((sum(top5[:i + 1]) / (i + 1)) for i, r in enumerate(top5) if r) / n_rel5 if n_rel5 else 0.0
    dcg = sum(1 / math.log2(i + 2) for i, r in enumerate(rel) if r)
    idcg = sum(1 / math.log2(i + 2) for i in range(sum(rel)))
    ndcg = dcg / idcg if idcg else 0.0

    refs = reference_sentences(q) if gold else []
    recall = None
    if refs:
        ctx_text = norm(" ".join(s["parent_text"] for s in secs[:5]))
        ctx_sents = [s for sec in secs[:5] for s in sents(sec["parent_text"])]
        ctx_vecs = emb(ctx_sents) if ctx_sents else []
        found = 0
        for r in refs:
            if norm(r) in ctx_text:
                found += 1
            elif ctx_vecs and max(cos(emb([r])[0], v) for v in ctx_vecs) >= sim:
                found += 1
        recall = found / len(refs)

    return {"hit1": first == 1, "hit5": bool(first and first <= 5), "mrr": 1 / first if first else 0.0,
            "ctx_precision": ap5, "ctx_recall": recall, "ndcg": ndcg, "first_rank": first or "",
            "n_refs": len(refs), "ms": ms,
            "top": "; ".join(f"{s['doc_name'][:18]} {s['parent_page_start']}-{s['parent_page_end']}" for s in secs[:5])}


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else float("nan")


def table(title: str, rows_by_mode: dict) -> str:
    cols = ["n", "Hit@1", "Hit@5", "MRR@10", "CtxPrecision@5", "CtxRecall@5", "nDCG@10", "ms"]
    out = [f"### {title}", "", "| mode | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
    for m, rows in rows_by_mode.items():
        v = [len(rows), mean(r["hit1"] for r in rows), mean(r["hit5"] for r in rows), mean(r["mrr"] for r in rows),
             mean(r["ctx_precision"] for r in rows), mean(r["ctx_recall"] for r in rows),
             mean(r["ndcg"] for r in rows), mean(r["ms"] for r in rows)]
        out.append(f"| {m} | {v[0]} | " + " | ".join(f"{x:.2f}" for x in v[1:7]) + f" | {v[7]:.0f} |")
    return "\n".join(out)


def abstention(ans: list[float], unans: list[float]) -> str:
    if not ans or not unans:
        return "No unanswerable questions in the test set: abstention not measured."
    pairs = [(a > u) + 0.5 * (a == u) for a in ans for u in unans]
    auc = sum(pairs) / len(pairs)
    best = max(sorted(set(ans + unans)),
               key=lambda t: (sum(a >= t for a in ans) / len(ans) + sum(u < t for u in unans) / len(unans)))
    tpr = sum(a >= best for a in ans) / len(ans)
    tnr = sum(u < best for u in unans) / len(unans)
    return (f"- Top dense score, answerable: mean {statistics.mean(ans):.3f} (min {min(ans):.3f})\n"
            f"- Top dense score, unanswerable: mean {statistics.mean(unans):.3f} (max {max(unans):.3f})\n"
            f"- Separation (AUROC): **{auc:.2f}** (1.0 = perfect, 0.5 = random)\n"
            f"- Best threshold {best:.3f}: keeps {tpr:.0%} of answerable, rejects {tnr:.0%} of unanswerable")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("testsets", nargs="+")
    ap.add_argument("--modes", default="hybrid,dense,bm25")
    ap.add_argument("--sim", type=float, default=0.85)
    ap.add_argument("--out", default="rag_eval")
    a = ap.parse_args()

    qs = []
    for spec in a.testsets:
        path, _, default_doc = spec.partition(":")
        for line in open(path, encoding="utf-8"):
            if line.strip():
                q = json.loads(line)
                q.setdefault("doc", default_doc)
                q["set"] = path.rsplit("/", 1)[-1]
                qs.append(q)
    modes = [m for m in a.modes.split(",") if m]

    details, by_mode, ans_scores, unans_scores = [], defaultdict(list), [], []
    t_start = time.time()
    for i, q in enumerate(qs, 1):
        unanswerable = q.get("type") == "unanswerable" or not q.get("gold_pages")
        top = dense_top_score(q["question"])
        (unans_scores if unanswerable else ans_scores).append(top)
        if not unanswerable:
            for m in modes:
                r = {"id": q.get("id", i), "set": q["set"], "type": q.get("type", ""), "mode": m,
                     "question": q["question"], **evaluate(q, m, a.sim)}
                details.append(r)
                by_mode[m].append(r)
        print(f"[{i}/{len(qs)}] {'(unanswerable) ' if unanswerable else ''}{q['question'][:70]}", flush=True)

    parts = ["# Offline RAG evaluation (no LLM)", "",
             f"Questions: {len(qs)} ({len(ans_scores)} answerable, {len(unans_scores)} unanswerable). "
             f"Similarity threshold: {a.sim}. Run time: {(time.time() - t_start) / 60:.1f} min.", "",
             table("Overall", by_mode)]
    for t in sorted({r["type"] for r in details if r["type"]}):
        parts += ["", table(f"Type: {t}", {m: [r for r in by_mode[m] if r["type"] == t] for m in modes})]
    for s in sorted({r["set"] for r in details}):
        parts += ["", table(f"Test set: {s}", {m: [r for r in by_mode[m] if r["set"] == s] for m in modes})]
    parts += ["", "### Abstention (can the system tell when the library has no answer?)", "",
              abstention(ans_scores, unans_scores)]
    m0 = modes[0]
    weak = [r for r in by_mode[m0] if not r["hit5"] or (r["ctx_recall"] is not None and r["ctx_recall"] < 0.5)]
    parts += ["", f"### Weak questions for `{m0}` (not in top 5, or recall < 0.5)", ""]
    def fmt_recall(x):
        return "-" if x is None else f"{x:.2f}"
    parts += [f"- **{r['id']}** ({r['type']}) rank {r['first_rank'] or '-'} | recall {fmt_recall(r['ctx_recall'])} "
              f"| got {r['top']} | {r['question']}" for r in weak] or ["- none"]
    report = "\n".join(parts) + "\n"
    open(f"{a.out}_report.md", "w", encoding="utf-8").write(report)
    with open(f"{a.out}_details.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(details[0].keys()))
        w.writeheader()
        w.writerows(details)
    print("\n" + report + f"\nSaved: {a.out}_report.md, {a.out}_details.csv")


if __name__ == "__main__":
    main()
