"""Test search from the mini PC terminal.
  python search_cli.py "your question" [--doc NAME] [--must WORDS] [-k 8]
"""
import argparse

import common as C

ap = argparse.ArgumentParser()
ap.add_argument("query")
ap.add_argument("--doc", default="")
ap.add_argument("--must", default="")
ap.add_argument("-k", type=int, default=4)
a = ap.parse_args()
points, err = C.search(a.query, a.doc, a.must, a.k)
print(err or C.format_hits(points))
