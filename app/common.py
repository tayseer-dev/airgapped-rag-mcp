"""Shared settings and helpers for the mini PC RAG service."""
import json
import os
from pathlib import Path

import requests
from qdrant_client import QdrantClient, models

import sparse

ROOT = Path(os.environ.get("RAG_ROOT", "/srv/rag"))
INBOX = ROOT / "inbox"
PROCESSED = ROOT / "processed"
FAILED = ROOT / "failed"
PAGES_DIR = ROOT / "pages"
REGISTRY = ROOT / "registry.json"

QDRANT_URL = os.environ.get("QDRANT_URL", "http://127.0.0.1:6333")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "bge-m3")
COLLECTION = os.environ.get("RAG_COLLECTION", "library")
OCR_LANGS = os.environ.get("RAG_OCR_LANGS", "eng+ara")

EMBED_BATCH = int(os.environ.get("RAG_EMBED_BATCH", "32"))
CANDIDATES = int(os.environ.get("RAG_CANDIDATES", "40"))   # per retriever, before fusion

_client = None


def qdrant() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(url=QDRANT_URL, timeout=120)
    return _client


def embed(texts: list[str]) -> list[list[float]]:
    r = requests.post(
        f"{OLLAMA_URL}/api/embed",
        json={"model": EMBED_MODEL, "input": texts, "keep_alive": "24h"},
        timeout=900,
    )
    r.raise_for_status()
    return r.json()["embeddings"]


def services_ready() -> bool:
    try:
        qdrant().get_collections()
        requests.get(f"{OLLAMA_URL}/api/tags", timeout=5).raise_for_status()
        return True
    except Exception:
        return False


def ensure_collection() -> None:
    c = qdrant()
    if c.collection_exists(COLLECTION):
        return
    dim = len(embed(["dimension probe"])[0])
    c.create_collection(
        COLLECTION,
        vectors_config={"dense": models.VectorParams(size=dim, distance=models.Distance.COSINE)},
        sparse_vectors_config={"bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)},
        on_disk_payload=True,
    )
    for field in ("doc_name", "sha256", "parent_id"):
        c.create_payload_index(COLLECTION, field, models.PayloadSchemaType.KEYWORD)
    c.create_payload_index(
        COLLECTION,
        "text",
        models.TextIndexParams(
            type=models.TextIndexType.TEXT,
            tokenizer=models.TokenizerType.WORD,
            lowercase=True,
            min_token_len=2,
            max_token_len=40,
        ),
    )


# ---------- registry (one entry per indexed file, keyed by SHA-256) ----------

def load_registry() -> dict:
    if REGISTRY.exists():
        return json.loads(REGISTRY.read_text("utf-8"))
    return {}


def save_registry(reg: dict) -> None:
    tmp = REGISTRY.with_suffix(".tmp")
    tmp.write_text(json.dumps(reg, ensure_ascii=False, indent=2), "utf-8")
    tmp.replace(REGISTRY)


def resolve_docs(name: str) -> list[dict]:
    """Exact name match first (case-insensitive), else substring match."""
    entries = list(load_registry().values())
    n = name.strip().lower()
    exact = [e for e in entries if e["doc_name"].lower() == n]
    return exact or [e for e in entries if n in e["doc_name"].lower()]


def read_pages(entry: dict, start: int, end: int) -> list[dict]:
    path = PAGES_DIR / f"{entry['sha256']}.jsonl"
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            if start <= p["page"] <= end:
                out.append(p)
            elif p["page"] > end:
                break
    return out


# ---------- search (hybrid: dense bge-m3 + BM25, fused with RRF, grouped by parent) ----------

def search(query: str, doc_name: str = "", must_contain: str = "", top_k: int = 6):
    """Returns (parents, error_message). Each parent = best-matching child + its parent context."""
    conds = []
    if doc_name:
        names = [e["doc_name"] for e in resolve_docs(doc_name)]
        if not names:
            return [], f"No indexed document matches '{doc_name}'. Use list_docs."
        conds.append(models.FieldCondition(key="doc_name", match=models.MatchAny(any=names)))
    if must_contain:
        conds.append(models.FieldCondition(key="text", match=models.MatchText(text=must_contain)))
    flt = models.Filter(must=conds) if conds else None
    top_k = max(1, min(int(top_k), 15))

    prefetch = [models.Prefetch(query=embed([query])[0], using="dense", limit=CANDIDATES, filter=flt)]
    idx, vals = sparse.query_vector(query)
    if idx:
        prefetch.append(models.Prefetch(query=models.SparseVector(indices=idx, values=vals),
                                        using="bm25", limit=CANDIDATES, filter=flt))
    res = qdrant().query_points(
        COLLECTION,
        prefetch=prefetch,
        query=models.FusionQuery(fusion=models.Fusion.RRF),
        limit=CANDIDATES,
        with_payload=True,
    )
    seen, parents = set(), []
    for p in res.points:                    # keep the best child per parent
        pid = p.payload["parent_id"]
        if pid in seen:
            continue
        seen.add(pid)
        parents.append({"score": p.score, **p.payload})
        if len(parents) >= top_k:
            break
    return parents, None


def _pages(a: int, b: int) -> str:
    return f"p. {a}" if a == b else f"pp. {a}-{b}"


def format_hits(parents: list[dict]) -> str:
    if not parents:
        return "No results."
    blocks = []
    for i, h in enumerate(parents, 1):
        head = f"[{i}] {h['doc_name']} | {_pages(h['parent_page_start'], h['parent_page_end'])}"
        if h.get("section"):
            head += f" | {h['section']}"
        head += f"\nBest match on {_pages(h['page_start'], h['page_end'])}: \"{h['text'][:200]}...\""
        blocks.append(f"{head}\n\n{h['parent_text']}")
    return "\n\n---\n\n".join(blocks)
