#!/usr/bin/env python3
"""Compare paper extraction with the publishers' own records for 59 open access articles. Downloads them from PubMed Central's public archive.

    python scripts/extraction_check.py [held_out|development] [--dir FOLDER]
"""
from __future__ import annotations

import argparse
import difflib
import html
import json
import re
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
BASE = "https://pmc-oa-opendata.s3.amazonaws.com"

from phdri.papers import analyse  # noqa: E402

plain = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()
words = lambda s: set(re.findall(r"\w+", (s or "").lower()))
letters = lambda s: re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def publisher(xml: str) -> dict:
    front = xml.split("<body", 1)[0]
    one = lambda rx: plain(m[1]) if (m := re.search(rx, front, re.S)) else None
    ab = [t for attrs, t in re.findall(r"<abstract([^>]*)>(.*?)</abstract>", front, re.S) if "abstract-type" not in attrs]
    return {"title": one(r"<article-title[^>]*>(.*?)</article-title>"), "doi": one(r'<article-id pub-id-type="doi">(.*?)<'), "abstract": plain(ab[0]) if ab else None}


def score(pdf: Path, xml: str) -> dict:
    """title: at least 95% the same letters. abstract: word overlap (F1) of at least 0.9. doi: identical."""
    got, want = analyse(pdf), publisher(xml)
    out = {"title": difflib.SequenceMatcher(None, letters(got["title"]), letters(want["title"]), False).ratio() > .95}
    if want["abstract"]:
        a, b = words(got["abstract"]), words(want["abstract"])
        out["abstract"] = 2 * len(a & b) / (len(a) + len(b)) >= .9
    if want["doi"]:
        out["doi"] = (got["doi"] or "").lower() == want["doi"].lower()
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("set", nargs="?", default="held_out", choices=["held_out", "development"])
    p.add_argument("--dir", help="keep the downloads here")
    a = p.parse_args()
    ids = json.loads((ROOT / "tests" / "data" / "published-papers.json").read_text(encoding="utf-8"))[a.set]
    with tempfile.TemporaryDirectory() as tmp:
        d, total = Path(a.dir or tmp), {}
        d.mkdir(parents=True, exist_ok=True)
        for i in ids:
            for ext in ("pdf", "xml"):
                f = d / f"{i}.{ext}"
                if not f.exists():
                    f.write_bytes(urllib.request.urlopen(f"{BASE}/{i}/{i}.{ext}", timeout=60).read())
            r = score(d / f"{i}.pdf", (d / f"{i}.xml").read_text(encoding="utf-8"))
            print(i, " ".join(f"{k}:{'yes' if v else 'NO'}" for k, v in r.items()))
            for k, v in r.items():
                total.setdefault(k, []).append(v)
        print(", ".join(f"{k} {sum(v)} of {len(v)}" for k, v in total.items()))


if __name__ == "__main__":
    main()
