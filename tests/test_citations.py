import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    sys.path.insert(0, str(p)) if str(p) not in sys.path else None

from phdri import citations as c, journals as j  # noqa: E402
from phdri.common import PhdriError  # noqa: E402

ART = dict(id="smith", type="article", title="Attention and memory in ageing", authors=[dict(family="Smith", given="John A."), dict(family="Lee", given="Mary-Ann")],
           year=2020, container="Memory Studies", volume="12", issue="3", pages="123-128", doi="10.1000/ABC")
BOOK = dict(id="popper", type="book", title="Logic of inquiry", authors=[dict(family="Popper", given="Karl")], year=1959, publisher="Hutchinson", place="London", edition="2")


@pytest.mark.parametrize("raw,want", [
    ("https://doi.org/10.1000/ABC.", "10.1000/abc"), ("doi:10.1016/S0140-6736(20)30183-5", "10.1016/s0140-6736(20)30183-5"), ("(10.1000/xyz)", "10.1000/xyz"),
    ("https://doi.org/10.1000%2Fxyz", "10.1000/xyz"), ("not a doi", None), ("", None), ("10.12/x", None)])
def test_normalise_doi(raw, want):
    assert c.normalise_doi(raw) == want


@pytest.mark.parametrize("style,want", [
    ("apa", "Smith, J. A., & Lee, M.-A. (2020). Attention and memory in ageing. *Memory Studies*, *12*(3), 123–128. https://doi.org/10.1000/abc"),
    ("ieee", "J. A. Smith and M.-A. Lee, “Attention and memory in ageing,” *Memory Studies*, vol. 12, no. 3, pp. 123–128, 2020, doi: 10.1000/abc."),
    ("harvard", "Smith, J.A. and Lee, M.-A. (2020) ‘Attention and memory in ageing’, *Memory Studies*, 12(3), pp. 123–128. Available at: https://doi.org/10.1000/abc"),
    ("mla", "Smith, John A., and Mary-Ann Lee. “Attention and memory in ageing.” *Memory Studies*, vol. 12, no. 3, 2020, pp. 123–128, https://doi.org/10.1000/abc."),
    ("chicago", "Smith, John A., and Mary-Ann Lee. 2020. “Attention and memory in ageing.” *Memory Studies* 12 (3): 123–128. https://doi.org/10.1000/abc."),
    ("vancouver", "Smith JA, Lee MA. Attention and memory in ageing. Memory Studies. 2020;12(3):123-8. doi: 10.1000/abc")])
def test_article_styles(style, want):
    r = c.format_reference(ART, style)
    assert r["text"] == want and r["complete"]


def test_missing_fields_are_reported_not_filled():
    r = c.format_reference(dict(type="article", title="Orphan", authors=[], year=None), "apa")
    assert not r["complete"] and {"authors", "year", "container"} <= set(r["missing"])
    assert "n.d." in r["text"]


def test_many_authors():
    many = [dict(family=f"Name{i:02d}", given="A.") for i in range(1, 23)]
    apa = c.format_reference({**ART, "authors": many}, "apa")["text"]
    assert "Name19, A., . . . Name22, A." in apa and "Name20" not in apa
    assert c.format_reference({**ART, "authors": many}, "ieee")["text"].startswith("A. Name01 et al.,")
    assert "Name06 A, et al." in c.format_reference({**ART, "authors": many}, "vancouver")["text"]


def test_same_author_year_suffixes_and_order():
    b = c.format_bibliography([{**ART, "id": "2", "title": "Zebra"}, BOOK, {**ART, "id": "1", "title": "Apple"}], "apa")
    assert [x["id"] for x in b["items"]] == ["popper", "1", "2"]
    assert "(2020a). Apple" in b["text"] and "(2020b). Zebra" in b["text"]


def test_bibtex():
    refs, warn = c.parse_bibtex(r'''
@string{jm = "Journal of " # "Things"}
@comment{ignored}
@article{a1, author = {G{\"o}del, Kurt and {World Health Organization} and Jos\'{e} van der Berg}, title = {The {DNA} of {\'E}t{\'e}}, journal = jm, year = 1931, pages = {1--9}, doi = {https://doi.org/10.1/x}}
@book{b1, author="Karl Popper", title="Logic", year="1959", publisher={Hutchinson}}
@article{bad, title = {never closed
''')
    a, b = refs
    assert a["authors"][0] == {"family": "Gödel", "given": "Kurt"} and a["authors"][1]["family"] == "World Health Organization" and a["authors"][2] == {"family": "van der Berg", "given": "José"}
    assert a["title"] == "The DNA of Été" and a["container"] == "Journal of Things" and a["pages"] == "1–9" and a["doi"] is None  # 10.1 is not a legal prefix
    assert b["authors"] == [{"family": "Popper", "given": "Karl"}]
    assert warn and "bad" in warn[0]


def test_load_errors(tmp_path):
    f = tmp_path / "x.ris"
    f.write_text("TY - JOUR")
    with pytest.raises(PhdriError) as e:
        c.load_references(f)
    assert e.value.code == "unsupported_type"
    f = tmp_path / "x.json"
    f.write_text('[{"type":"article-journal","title":"T","author":[{"family":"Doe","given":"J"}],"issued":{"date-parts":[[2001]]}}]')
    assert c.load_references(f)[0]["year"] == 2001


def test_author_date_consistency():
    refs = [ART, BOOK, dict(id="many", type="article", title="M", authors=[dict(family=x) for x in ("García", "Bo", "Cy")], year=2018, container="J", volume="1", pages="1"),
            dict(id="unused", type="book", title="U", authors=[dict(family="Unused")], year=2000, publisher="P")]
    text = ("Memory declines (Smith & Lee, 2020; García et al., 2018). Popper (1959, p. 4) disagreed. As Ghost (1999) noted, and see (Popper, 1960). "
            "Values rose in March (2020) and Table 2 (2019).\n\n" + "More text. " * 30 + "\nReferences\nUnused (2000)")
    r = c.check_citations(text, refs)
    assert r["citation_style"] == "author-date" and r["reference_section_ignored"]
    assert [m["citation"] for m in r["missing_from_list"]] == ["Ghost, 1999"]
    assert [m["citation"] for m in r["year_mismatches"]] == ["Popper, 1960"]
    assert r["not_cited"] == ["unused"] and not r["consistent"]


def test_author_date_suffix_and_ambiguity():
    refs = [{**ART, "id": "a", "year": "2020a"}, {**ART, "id": "b", "year": "2020b"}]
    assert c.check_citations("Shown twice (Smith & Lee, 2020a, 2020b).", refs)["consistent"]
    assert c.check_citations("Shown twice (Smith & Lee, 2020a, b).", refs)["consistent"]
    assert c.check_citations("Unclear (Smith & Lee, 2020).", refs)["ambiguous"]


def test_numeric_consistency():
    refs = [{**ART, "id": str(i), "title": f"Title {i}"} for i in range(1, 7)]
    ok = c.check_citations("First [1], then [2]–[4] and [5, 6].", refs)
    assert ok["citation_style"] == "numeric" and ok["consistent"]
    bad = c.check_citations("First [2], then [1], then [9].", refs)
    assert bad["out_of_order"] and bad["missing_from_list"] and bad["not_cited"] == ["3", "4", "5", "6"]


def test_no_citations_is_not_a_pass():
    assert not c.check_citations("Plain text.", [ART])["consistent"]


def test_duplicates():
    d = c.find_duplicates([ART, {**ART, "id": "2", "title": "Other"}, {**BOOK, "title": "Trial results part 1"}, {**BOOK, "id": "p2", "title": "Trial results part 2"}])
    assert len(d) == 1 and d[0]["reason"] == "same DOI"


def test_issn():
    assert j.valid_issn("0378-5955") and j.valid_issn("2434-561X") and not j.valid_issn("0378-5954") and not j.valid_issn("x")


def test_match_ranks_by_scope():
    a = "We study cognitive ageing and episodic memory in older adults using longitudinal cohort data and neuroimaging to explain decline in memory performance over time."
    r = j.match(a, [dict(name="Steel", scope="structural steel, concrete, bridges and seismic engineering design"), dict(name="Mem", scope="episodic memory, cognitive ageing and neuroimaging of older adults"), dict(name="None")])
    assert r["ranking"][0]["journal"] == "Mem" and r["ranking"][1]["overlap_score"] == 0 and r["not_ranked_scope_missing_or_too_short"] == ["None"]


def ev(ans, **kw):
    return {"answer": ans, "source": "https://example.org/x", "checked_on": "2026-01-10", **kw}


def test_journal_verdicts():
    a = lambda **ch: j.assess({"journal": "J", "checks": ch})
    assert a()["verdict"] == "insufficient_evidence"
    assert a(unsolicited_pressure=ev("yes"))["verdict"] == "caution"
    assert a(metrics_genuine=ev("no"))["verdict"] == "caution"  # one sign is never enough
    assert a(metrics_genuine=ev("no"), index_claims_verified=ev("no"))["verdict"] == "serious_concerns"
    assert a(doaj_listed=ev("no"), cope_member=ev("no"))["verdict"] == "insufficient_evidence"
    good = {k: ev("yes") for k in ("issn_registered", "publisher_identified", "editors_verified", "peer_review_described", "fees_transparent", "index_claims_verified")}
    assert a(**good)["verdict"] == "no_concerns_found"


def test_journal_evidence_needs_a_source():
    r = j.assess({"journal": "J", "checks": {"metrics_genuine": {"answer": "no"}, "index_claims_verified": {"answer": "no"}}})
    assert r["verdict"] == "insufficient_evidence" and len(r["evidence_rejected"]) == 2


def test_heading_does_not_join_the_next_author():
    refs = [{"id": "s", "type": "article", "title": "T", "authors": [{"family": "Smith", "given": "J"}], "year": 2019}]
    r = c.check_citations("# Introduction\nSmith (2019) argued this.\n\n2 Methods\nSmith (2019) did that.", refs)
    assert r["consistent"], r


def test_an_arxiv_number_is_looked_up(monkeypatch):
    asked = []
    monkeypatch.setattr(c, "verify_doi", lambda d, *a: asked.append(d) or {"doi": d, "status": "verified", "checked": True, "reason": ""})
    refs = [{"id": "a", "type": "article", "title": "T", "url": "https://arxiv.org/abs/2101.00001v2"}, {"id": "b", "type": "article", "title": "T", "container": "arXiv preprint arXiv:1901.12345"},
            {"id": "c", "type": "article", "title": "T", "url": "https://arxiv.org/abs/cs/0112017"}, {"id": "d", "type": "article", "title": "T", "url": "https://example.org/2101.00001"}]
    r = c.verify_references(refs)
    assert asked == ["10.48550/arxiv.2101.00001", "10.48550/arxiv.1901.12345", "10.48550/arxiv.cs/0112017"]
    assert "arXiv number" in r["items"][0]["looked_up_by"] and r["items"][3]["status"] == "unverified"
