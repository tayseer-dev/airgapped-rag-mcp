"""Watch the inbox folder (Samba share). Ingest each new PDF when its upload is complete."""
import os
import shutil
import time
import traceback
from pathlib import Path

import common as C
from ingest import ingest_file

POLL = int(os.environ.get("RAG_POLL_SECONDS", "15"))
SETTLE = int(os.environ.get("RAG_SETTLE_SECONDS", "30"))   # file unchanged this long = copy finished


def log(msg: str) -> None:
    print(msg, flush=True)


def unique_dest(folder: Path, name: str) -> Path:
    dest = folder / name
    n = 1
    while dest.exists():
        dest = folder / f"{Path(name).stem} ({n}){Path(name).suffix}"
        n += 1
    return dest


def main() -> None:
    for d in (C.INBOX, C.PROCESSED, C.FAILED, C.PAGES_DIR):
        d.mkdir(parents=True, exist_ok=True)
    log(f"watching {C.INBOX}")
    seen: dict[Path, tuple] = {}
    while True:
        if not C.services_ready():
            log("waiting for Qdrant / Ollama ...")
            time.sleep(POLL)
            continue
        now = time.time()
        for f in sorted(C.INBOX.iterdir()):
            if not f.is_file() or f.name.startswith((".", "~$")) or f.suffix.lower() != ".pdf":
                continue
            st = f.stat()
            sig = (st.st_size, st.st_mtime)
            if seen.get(f) != sig:
                seen[f] = sig
                continue
            if now - st.st_mtime < SETTLE:
                continue
            seen.pop(f, None)
            try:
                ingest_file(f, log=log)
                shutil.move(str(f), unique_dest(C.PROCESSED, f.name))
            except Exception:
                if not C.services_ready():        # service went down mid-run: retry later
                    log(f"services down while processing {f.name}; will retry")
                    continue
                err = traceback.format_exc()
                log(f"FAILED {f.name}\n{err}")
                dest = unique_dest(C.FAILED, f.name)
                shutil.move(str(f), dest)
                dest.with_suffix(".error.txt").write_text(err, "utf-8")
        time.sleep(POLL)


if __name__ == "__main__":
    main()
