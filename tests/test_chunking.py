import chunking as K

LONG = " ".join(f"Sentence {i} explains Microsoft 365 E5 compliance feature number {i}." for i in range(60))
TABLE = "| SKU | Name | Price |\n|---|---|---|\n" + "\n".join(f"| SC-{i:03d} | Item {i} | {i * 10} |" for i in range(120))
PAGES = [
    {"page": 1, "section": "", "text": "# Guide\n\n## 1. Overview\n\nThis guide covers E5.\n\n- item one\n- item two wraps\n  onto next line\n- item three"},
    {"page": 2, "section": "", "text": "## 2. Compliance\n\n" + LONG},
    {"page": 3, "section": "", "text": "### 2.1 Price list\n\n" + TABLE},
    {"page": 4, "section": "", "text": "## 3. العربية\n\nهذه فقرة عن الامتثال والحوكمة. هل تدعم المنصة اللغة العربية؟ نعم.\n\nفقرة ثانية."},
]


def test_sizes_and_pages():
    parents = K.chunk_document(PAGES, has_toc=False)
    assert parents
    for p in parents:
        assert len(p["text"]) <= K.PARENT_CHARS + 100
        assert p["page_start"] <= p["page_end"]
        for c in p["children"]:
            assert len(c["text"]) <= K.CHILD_CHARS + 80
            assert p["page_start"] <= c["page_start"] <= c["page_end"] <= p["page_end"]


def test_sections_never_mixed():
    parents = K.chunk_document(PAGES, has_toc=False)
    sections = [p["section"] for p in parents]
    assert "Guide > 1. Overview" in sections
    assert "Guide > 2. Compliance > 2.1 Price list" in sections
    assert all("2.1 Price list" not in p["text"] or p["section"].endswith("Price list") for p in parents)


def test_table_header_repeated():
    parents = K.chunk_document(PAGES, has_toc=False)
    tables = [c for p in parents for c in p["children"] if c["kind"] == "table"]
    assert len(tables) > 1
    assert all(c["text"].startswith("| SKU | Name | Price |\n|---|---|---|") for c in tables)


def test_list_items_stay_on_own_lines():
    first = K.chunk_document(PAGES, has_toc=False)[0]["children"][0]["text"]
    assert "\n- item two wraps onto next line\n" in first


def test_toc_sections():
    pages = [dict(p, section="Part A") for p in PAGES[:2]] + [dict(p, section="Part B") for p in PAGES[2:]]
    sections = {p["section"] for p in K.chunk_document(pages, has_toc=True)}
    assert "Part A > 2. Compliance" in sections
    assert any(s.startswith("Part B") for s in sections)


def test_toc_paths():
    toc = [[1, "Intro", 1], [2, "Setup", 3], [1, "Usage", 5]]
    assert K._toc_paths(toc, 6) == ["Intro", "Intro", "Intro > Setup", "Intro > Setup", "Usage", "Usage"]
