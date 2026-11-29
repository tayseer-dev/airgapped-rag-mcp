"""Show the library and the ingestion queue.
  /srv/rag/venv/bin/python /srv/rag/app/status.py
"""
import common as C


def main() -> None:
    reg = C.load_registry()
    print(f"{'Document':45} {'Pages':>6} {'Sections':>9} {'Chunks':>7}  {'Indexed (UTC)':16} {'Minutes':>7}")
    for e in sorted(reg.values(), key=lambda e: e["ingested_at"]):
        print(f"{e['doc_name'][:45]:45} {e['pages']:>6} {e.get('parents', '-'):>9} {e['chunks']:>7}  "
              f"{e['ingested_at'][:16]:16} {e.get('seconds', 0) // 60:>7}")
    print(f"{len(reg)} documents, {sum(e['pages'] for e in reg.values())} pages, "
          f"{sum(e['chunks'] for e in reg.values())} chunks\n")
    for name, folder in (("Waiting / in progress", C.INBOX), ("Failed", C.FAILED)):
        files = sorted(p.name for p in folder.glob("*.pdf")) if folder.exists() else []
        print(f"{name}: {len(files)}")
        for f in files:
            print(f"  - {f}")


if __name__ == "__main__":
    main()
