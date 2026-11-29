"""Ingest one PDF: (OCR if needed) -> Markdown pages -> parent/child chunks
-> dense (bge-m3) + sparse (BM25) vectors for each child -> Qdrant.

Usage:
  python ingest.py FILE.pdf [--force]
  python ingest.py --delete "Document name"
"""
import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import fitz  # PyMuPDF
from qdrant_client import models

import chunking
import common as C
import sparse


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# ---------- OCR ----------

def needs_ocr(pdf_path: Path, sample: int = 40, min_chars: int = 30, ratio: float = 0.3) -> bool:
    """True if many sampled pages have (almost) no text layer -> scanned PDF."""
    with fitz.open(pdf_path) as doc:
        n = doc.page_count
        if n == 0:
            return False
        idx = list(range(0, n, max(1, n // sample)))[:sample]
        empty = sum(1 for i in idx if len(doc[i].get_text("text").strip()) < min_chars)
        return empty / len(idx) >= ratio


def run_ocr(src: Path, dst: Path) -> None:
    cmd = ["ocrmypdf", "--skip-text", "-l", C.OCR_LANGS,
           "--jobs", str(os.cpu_count() or 2),
           "--output-type", "pdf", "--optimize", "0", str(src), str(dst)]
    subprocess.run(cmd, check=True)


def embed_text(doc_name: str, section: str, text: str) -> str:
    """Context header: a child chunk often lacks the document and section words."""
    head = f"Document: {doc_name}"
    if section:
        head += f"\nSection: {section}"
    return f"{head}\n\n{text}"


# ---------- main pipeline ----------

def delete_doc(doc_name: str, log=print) -> int:
    reg = C.load_registry()
    victims = [k for k, v in reg.items() if v["doc_name"] == doc_name]
    C.qdrant().delete(C.COLLECTION, points_selector=models.FilterSelector(filter=models.Filter(
        must=[models.FieldCondition(key="doc_name", match=models.MatchValue(value=doc_name))])))
    for k in victims:
        (C.PAGES_DIR / f"{k}.jsonl").unlink(missing_ok=True)
        del reg[k]
    C.save_registry(reg)
    log(f"deleted '{doc_name}' ({len(victims)} version(s))")
    return len(victims)


def ingest_file(path, force: bool = False, log=print) -> dict:
    path = Path(path)
    C.ensure_collection()
    sha = sha256_file(path)
    reg = C.load_registry()
    if sha in reg and not force:
        log(f"skip: {path.name} is already indexed as '{reg[sha]['doc_name']}'")
        return reg[sha]

    doc_name = path.stem
    t0 = time.time()
    ocr_used = False
    with tempfile.TemporaryDirectory() as td:
        work = path
        if needs_ocr(path):
            log(f"{path.name}: scanned pages found -> OCR ({C.OCR_LANGS}). This can take a long time.")
            work = Path(td) / "ocr.pdf"
            run_ocr(path, work)
            ocr_used = True
        pages, has_toc, used_md = chunking.extract_pages(work, log=log)
    parents = chunking.chunk_document(pages, has_toc)
    if not parents:
        raise RuntimeError("No text extracted from PDF")
    children = []
    for pi, par in enumerate(parents):
        for ch in par["children"]:
            children.append({
                "text": ch["text"],
                "kind": ch["kind"],
                "page_start": ch["page_start"],
                "page_end": ch["page_end"],
                "section": par["section"],
                "parent_id": f"{sha}:{pi}",
                "parent_text": par["text"],
                "parent_page_start": par["page_start"],
                "parent_page_end": par["page_end"],
            })
    log(f"{path.name}: {len(pages)} pages ({'markdown' if used_md else 'plain'}, "
        f"{'outline' if has_toc else 'no outline'}) -> {len(parents)} parents, {len(children)} children")

    # Replace older versions with the same name, and any partial run of this file.
    client = C.qdrant()
    client.delete(C.COLLECTION, points_selector=models.FilterSelector(filter=models.Filter(should=[
        models.FieldCondition(key="doc_name", match=models.MatchValue(value=doc_name)),
        models.FieldCondition(key="sha256", match=models.MatchValue(value=sha)),
    ])))
    reg = C.load_registry()
    for k in [k for k, v in reg.items() if v["doc_name"] == doc_name or k == sha]:
        (C.PAGES_DIR / f"{k}.jsonl").unlink(missing_ok=True)
        del reg[k]
    C.save_registry(reg)

    C.PAGES_DIR.mkdir(parents=True, exist_ok=True)
    with open(C.PAGES_DIR / f"{sha}.jsonl", "w", encoding="utf-8") as f:
        for p in pages:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")

    B = C.EMBED_BATCH
    t_embed = time.time()
    for i in range(0, len(children), B):
        batch = children[i:i + B]
        texts = [embed_text(doc_name, c["section"], c["text"]) for c in batch]
        dense = C.embed(texts)
        points = []
        for j, (c, t, v) in enumerate(zip(batch, texts, dense)):
            si, sv = sparse.doc_vector(t)
            points.append(models.PointStruct(
                id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"{sha}:c{i + j}")),
                vector={"dense": v, "bm25": models.SparseVector(indices=si, values=sv)},
                payload={**c, "doc_name": doc_name, "sha256": sha, "chunk": i + j},
            ))
        client.upsert(C.COLLECTION, points=points, wait=True)
        done = min(i + B, len(children))
        rate = done / max(time.time() - t_embed, 1e-6)
        log(f"  {done}/{len(children)} chunks ({rate:.1f}/s, ~{(len(children) - done) / rate / 60:.0f} min left)")

    entry = {
        "doc_name": doc_name,
        "file_name": path.name,
        "sha256": sha,
        "pages": len(pages),
        "parents": len(parents),
        "chunks": len(children),
        "markdown": used_md,
        "ocr": ocr_used,
        "ingested_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seconds": round(time.time() - t0),
    }
    reg = C.load_registry()
    reg[sha] = entry
    C.save_registry(reg)
    log(f"done: '{doc_name}' in {entry['seconds']} s")
    return entry


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf", nargs="?")
    ap.add_argument("--force", action="store_true", help="re-index even if already indexed")
    ap.add_argument("--delete", metavar="DOC_NAME", help="remove a document from the index")
    a = ap.parse_args()
    if a.delete:
        delete_doc(a.delete)
    elif a.pdf:
        ingest_file(a.pdf, force=a.force)
    else:
        ap.print_help()
