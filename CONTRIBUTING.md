# Contributing

Thank you for helping. Issues and pull requests are welcome.

## Report a problem

Open an issue with the **Bug report** template. Include:
- server hardware, Debian version, RAM
- the output of `systemctl status rag-watcher rag-mcp --no-pager`
- the last lines of `journalctl -u rag-watcher -n 50 --no-pager` (or `rag-mcp`)
- for search quality problems: the question, what you expected (document and page), and what came back

**Never attach private documents, test sets made from them, or logs that contain their text.**

## Development

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt pytest
pytest -q
```
The unit tests don't need Qdrant or Ollama. To test against a real server, copy your changed files to `/srv/rag/app/` and restart the services.

## Pull requests

- Keep changes focused: one topic per pull request.
- Add or update tests in `tests/` for logic changes (chunking, BM25, scoring).
- If you change retrieval (chunking, search, model), run `app/eval_rag_offline.py` before and after the change, and paste both summary tables in the pull request.
- Update the docs and `CHANGELOG.md` when behavior or setup changes.
- Docs are written in simple, short sentences, so that non-native English speakers can follow them.
