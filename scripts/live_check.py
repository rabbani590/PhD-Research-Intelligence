#!/usr/bin/env python3
"""Make one small real request to each public service and check the answer. Needs network; sends no personal data."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from integrations import funding  # noqa: E402
from integrations.search import get_metadata, search_papers  # noqa: E402
from phdri.citations import verify_doi  # noqa: E402
from phdri.common import PhdriError  # noqa: E402

WATSON = "10.1038/171737a0"  # Watson and Crick, Nature, 1953


def expect(got, want):
    if got != want:
        raise AssertionError(f"expected {want!r}, got {got!r}")


def found(source):
    r = search_papers("molecular structure of nucleic acids", source, 3)
    items = r["papers"]
    if not items or not items[0].get("title") or not any(i.get("year") for i in items):
        raise AssertionError(f"no usable records: {str(r)[:300]}")


def citation_links():
    """A 2015 review and one paper that it cites: the link must come back from OpenAlex."""
    import json
    import tempfile

    from phdri import kgraph

    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "r.json"
        f.write_text(json.dumps([{"title": "Deep learning", "doi": "10.1038/nature14539", "year": 2015}, {"title": "Gradient-based learning applied to document recognition", "doi": "10.1109/5.726791", "year": 1998}]))
        kgraph.build([str(f)], Path(d) / "g.json")
        g = kgraph.load(Path(d) / "g.json")
        kgraph.add_citations(g)
    return [e for e in g["edges"] if e["type"] == "cites"]


def zotero_library():
    """The public library that Zotero's own documentation uses as its example."""
    import os

    os.environ["ZOTERO_LIBRARY"] = "users/475425"
    try:
        return search_papers("research", "zotero", 5)["papers"]
    finally:
        del os.environ["ZOTERO_LIBRARY"]


def field_records():
    """A small fetch for bibliometrics: records with years and countries."""
    import tempfile

    from phdri import biblio

    with tempfile.TemporaryDirectory() as d:
        biblio.fetch("bibliometrics", Path(d) / "r.json", 25)
        return biblio.load([Path(d) / "r.json"])["records"]


CHECKS = {
    "crossref: real DOI verifies": lambda: expect(verify_doi(WATSON, "Molecular Structure of Nucleic Acids: A Structure for Deoxyribose Nucleic Acid", 1953, "Watson")["status"], "verified"),
    "crossref: wrong title is a mismatch": lambda: expect(verify_doi(WATSON, "Effects of coffee on sleep", 2011, "Smith")["status"], "mismatch"),
    "doi.org: invented DOI is not found": lambda: expect(verify_doi("10.1038/this-does-not-exist-000000")["status"], "not_found"),
    "datacite: dataset DOI is not called missing": lambda: expect(verify_doi("10.5281/zenodo.3242074")["status"], "resolved"),
    "crossref: retracted paper is reported": lambda: expect(verify_doi("10.1016/S0140-6736(97)11096-0")["status"], "retracted"),
    "pilot: right sample reference": lambda: expect(verify_doi("10.1038/nature14539", "Deep learning", 2015, "LeCun")["status"], "verified"),
    "pilot: DOI of another paper": lambda: expect(verify_doi("10.1038/nature14236", "Long short-term memory", 1997, "Hochreiter")["status"], "mismatch"),
    "pilot: right DOI named in the guide": lambda: expect(verify_doi("10.1162/neco.1997.9.8.1735", "Long Short-Term Memory", 1997, "Hochreiter")["status"], "verified"),
    "pilot: invented reference": lambda: expect(verify_doi("10.1007/s11162-019-99999-4")["status"], "not_found"),
    "crossref: search": lambda: found("crossref"),
    "openalex: search": lambda: found("openalex"),
    "pubmed: search": lambda: found("pubmed"),
    "pubmed: metadata by PMID": lambda: expect(bool(get_metadata("PMID:13054692")), True),
    "semantic_scholar: search": lambda: found("semantic_scholar"),
    "zotero: public library": lambda: expect(any(p.get("title") for p in zotero_library()), True),
    "openalex: citation links": lambda: expect(bool(citation_links()), True),
    "openalex: records for bibliometrics": lambda: expect(sum(bool(r["year"]) for r in field_records()) > 15, True),
    "grants.gov: search": lambda: expect(bool(funding.opportunities("health", 3)["opportunities"]), True),
    "nih_reporter: search": lambda: expect(bool(funding.nih_projects("sleep", 3)["awards"]), True),
    "openalex: awards": lambda: expect(bool(funding.openalex_awards("sleep", 3)["awards"]), True),
}

failed = limited = 0
for name, fn in CHECKS.items():
    try:
        fn()
        print(f"PASS  {name}")
    except PhdriError as exc:
        if exc.code == "rate_limited":  # expected at times for keyless use; says nothing about the code
            limited += 1
            print(f"LIMIT {name}: {exc.message}")
            continue
        failed += 1
        print(f"FAIL  {name}: {exc.code}: {exc.message}")
    except Exception as exc:
        failed += 1
        print(f"FAIL  {name}: {type(exc).__name__}: {str(exc)[:300]}")
print(f"{len(CHECKS) - failed - limited} of {len(CHECKS)} live checks passed, {limited} rate limited")
raise SystemExit(bool(failed))
