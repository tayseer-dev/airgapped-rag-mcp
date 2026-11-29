import eval_retrieval as E

SECS = [
    {"doc_name": "Manual-FAQ", "parent_page_start": 21, "parent_page_end": 21, "parent_text": "other text"},
    {"doc_name": "manual", "parent_page_start": 20, "parent_page_end": 22, "parent_text": "Transcripts are stored for 30 days."},
]


def test_document_must_match():
    r = E.score(SECS, {21}, "stored for 30 days", "manual")
    assert r["first_rank"] == 2 and r["hit3"] and not r["hit1"] and r["mrr"] == 0.5 and r["ans5"]


def test_without_document():
    r = E.score(SECS, {21}, "", "")
    assert r["first_rank"] == 1 and r["mrr"] == 1.0 and not r["ans5"]


def test_miss():
    r = E.score(SECS, {99}, "nothing", "manual")
    assert r["first_rank"] == "" and r["mrr"] == 0.0 and not r["hit5"]
