"""BM25 sparse vectors for Qdrant (keyword half of hybrid search).

Qdrant applies IDF itself (collection created with modifier=IDF). Here we only build the
term-frequency part. Works for English and Arabic; keeps product codes like SC-200, M365, v1.2.
"""
import re
import zlib
from collections import Counter

K1, B, AVG_LEN = 1.2, 0.75, 110

_AR_DIAC = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")   # tashkeel + tatweel
_AR_WORD = re.compile(r"^[؀-ۿ]+$")
_TOKEN = re.compile(r"\w+(?:[-./]\w+)*", re.UNICODE)
_AR_PREFIXES = ("وال", "بال", "كال", "فال", "لل", "ال")
_STOP = set("""a an and are as at be by for from has have in is it its of on or that the this
to was were will with which not no can may shall should must also than then such""".split())


def normalize(text: str) -> str:
    t = _AR_DIAC.sub("", text.lower())
    t = re.sub("[إأآٱ]", "ا", t)
    return t.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")


def tokenize(text: str) -> list[str]:
    toks = []
    for tok in _TOKEN.findall(normalize(text)):
        tok = tok.strip("._-/")
        if not tok:
            continue
        cands = [tok]
        if any(c in tok for c in "-./"):
            cands += [p for p in re.split(r"[-./]", tok) if p]
        for c in cands:
            if _AR_WORD.match(c) and len(c) > 4:
                for pre in _AR_PREFIXES:
                    if c.startswith(pre) and len(c) - len(pre) >= 3:
                        c = c[len(pre):]
                        break
            if c in _STOP or (len(c) < 2 and not c.isdigit()):
                continue
            toks.append(c)
    return toks


def _index(tok: str) -> int:
    return zlib.crc32(tok.encode("utf-8"))


def doc_vector(text: str) -> tuple[list[int], list[float]]:
    tf = Counter(tokenize(text))
    dl = sum(tf.values()) or 1
    vals: dict[int, float] = {}
    for tok, f in tf.items():
        i = _index(tok)
        vals[i] = vals.get(i, 0.0) + f * (K1 + 1) / (f + K1 * (1 - B + B * dl / AVG_LEN))
    idx = sorted(vals)
    return idx, [vals[i] for i in idx]


def query_vector(text: str) -> tuple[list[int], list[float]]:
    idx = sorted({_index(t) for t in tokenize(text)})
    return idx, [1.0] * len(idx)
