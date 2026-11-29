import sparse as S


def test_tokenize_codes_and_arabic():
    toks = S.tokenize("Does SC-200 cover الامتثال والحوكمة in M365 v1.2? الإمتثال")
    assert {"sc-200", "sc", "200", "m365", "v1.2"} <= set(toks)
    assert toks.count("امتثال") == 2          # hamza variants and the ال prefix are normalized
    assert "حوكمه" in toks                     # ta marbuta normalized
    assert "does" in toks and "in" not in toks  # stop words removed


def test_vectors_sorted_unique():
    idx, vals = S.doc_vector("SC-200 SC-200 exam exam exam")
    assert idx == sorted(set(idx)) and len(idx) == len(vals)
    assert all(v > 0 for v in vals)
    qi, qv = S.query_vector("exam exam")
    assert len(qi) == 1 and qv == [1.0]


def test_empty():
    assert S.query_vector("the of and") == ([], [])
