"""Clients are tested against recorded-shape replies from a fake transport. No live service is contacted."""
import asyncio
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    sys.path.insert(0, str(p)) if str(p) not in sys.path else None

requests = pytest.importorskip("requests")
from integrations import crossref, http, jupyter, openalex, pubmed, rbridge, search, semantic_scholar, zotero  # noqa: E402
from phdri import citations  # noqa: E402
from phdri.common import PhdriError  # noqa: E402

CR = {"DOI": "10.1000/ABC", "type": "journal-article", "title": ["Attention and <i>memory</i>"], "author": [{"family": "Smith", "given": "John"}], "issued": {"date-parts": [[2020, 1]]},
      "container-title": ["Memory Studies"], "volume": "12", "page": "1-9", "publisher": "P", "is-referenced-by-count": 4, "URL": "https://doi.org/10.1000/abc"}
OA = {"id": "https://openalex.org/W1", "title": "Attention and memory", "type": "article", "publication_year": 2020, "doi": "https://doi.org/10.1000/abc", "authorships": [{"author": {"display_name": "Ludwig van Beethoven"}}],
      "abstract_inverted_index": {"Hello": [0], "world": [1]}, "cited_by_count": 5, "biblio": {"first_page": "1", "last_page": "9"}, "is_retracted": False, "open_access": {"oa_url": None}}


class Net:
    """Answers by URL fragment; records what was sent."""

    def __init__(self):
        self.routes, self.calls, self.sleeps = [], [], []

    def on(self, part, body="", status=200, headers=None, times=None):
        self.routes.append([part, body, status, headers or {}, times])

    def get(self, url, params=None, headers=None, **kw):
        self.calls.append({"url": url, "params": params, "headers": headers})
        for r in self.routes:
            if r[0] in url and r[4] != 0:
                if r[4]:
                    r[4] -= 1
                if isinstance(r[1], Exception):
                    raise r[1]
                resp = requests.Response()
                resp.status_code = r[2]
                resp._content = (r[1] if isinstance(r[1], str) else json.dumps(r[1])).encode()
                resp.headers.update(r[3])
                return resp
        raise AssertionError(f"unexpected call to {url}")


@pytest.fixture
def net(monkeypatch):
    for k in list(os.environ):
        if k.startswith("PHDRI_") or k in ("OPENALEX_API_KEY", "NCBI_API_KEY", "SEMANTIC_SCHOLAR_API_KEY", "ZOTERO_API_KEY", "ZOTERO_LIBRARY"):
            monkeypatch.delenv(k)
    n = Net()
    monkeypatch.setattr(http, "session", lambda: n)
    monkeypatch.setattr(http.time, "sleep", n.sleeps.append)
    monkeypatch.setattr(http, "_last", {})
    return n


def code(fn, *a, **k):
    with pytest.raises(PhdriError) as e:
        fn(*a, **k)
    return e.value.code


def test_error_codes(net):
    for status, want in ((404, "not_found"), (403, "auth_failed"), (500, "service_error"), (429, "rate_limited"), (400, "service_error")):
        net.routes = []
        net.on("crossref", status=status)
        assert code(crossref.work, "10.1000/abc") == want
    net.routes = []
    net.on("crossref", requests.ConnectionError("https://x/?api_key=SECRET"))
    with pytest.raises(PhdriError) as e:
        crossref.work("10.1000/abc")
    assert e.value.code == "network_error" and "SECRET" not in str(e.value.as_dict())


def test_retry_after_is_respected(net):
    net.on("crossref", status=429, headers={"Retry-After": "7"}, times=1)
    net.on("crossref", {"message": CR})
    assert crossref.work("10.1000/abc")["title"] == "Attention and memory"
    assert any(7 <= s < 8 for s in net.sleeps)


def test_long_wait_is_not_slept(net):
    net.on("crossref", status=429, headers={"Retry-After": "3600"})
    assert code(crossref.work, "10.1000/abc") == "rate_limited" and len(net.calls) == 1


def test_offline_blocks_everything(net, monkeypatch):
    monkeypatch.setenv("PHDRI_OFFLINE", "1")
    assert code(search.search_papers, "x") == "offline" and not net.calls
    r = citations.verify_doi("10.1000/abc", "Attention and memory")
    assert r["status"] == "unverified" and not r["checked"]


def test_no_personal_data_unless_configured(net, monkeypatch):
    net.on("crossref", {"message": CR})
    crossref.work("10.1000/abc")
    assert "mailto" not in net.calls[0]["params"] and "@" not in http.USER_AGENT
    monkeypatch.setenv("PHDRI_CONTACT_EMAIL", "me@example.org")
    crossref.work("10.1000/abc")
    assert net.calls[1]["params"]["mailto"] == "me@example.org"


def test_cache_holds_no_key(net, monkeypatch, tmp_path):
    monkeypatch.setenv("PHDRI_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("NCBI_API_KEY", "SECRET")
    net.on("efetch", "<PubmedArticleSet/>")
    pubmed.fetch(["1"])
    pubmed.fetch(["1"])
    assert len(net.calls) == 1 and all("SECRET" not in f.read_text() + f.name for f in tmp_path.iterdir())


def test_unexpanded_variable_is_ignored(monkeypatch):
    monkeypatch.setenv("OPENALEX_API_KEY", "${OPENALEX_API_KEY}")
    assert http.env("OPENALEX_API_KEY") is None


def test_openalex_shape(net, monkeypatch):
    monkeypatch.setenv("OPENALEX_API_KEY", "K")
    net.on("openalex", {"results": [OA]})
    p = openalex.search("memory", 5, 2019)[0]
    assert p["authors"] == [{"family": "van Beethoven", "given": "Ludwig"}] and p["abstract"] == "Hello world" and p["pages"] == "1-9" and p["doi"] == "10.1000/abc"
    assert net.calls[0]["headers"]["Authorization"] == "Bearer K" and "K" not in net.calls[0]["params"].values()


XML = """<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>123</PMID><Article><Journal><Title>BMJ</Title><JournalIssue><Volume>1</Volume><PubDate><MedlineDate>2019 Nov-Dec</MedlineDate></PubDate></JournalIssue></Journal>
<ArticleTitle>A <i>good</i> trial.</ArticleTitle><Abstract><AbstractText Label="AIM">To test.</AbstractText></Abstract><AuthorList><Author><LastName>Doe</LastName><ForeName>Jane</ForeName></Author></AuthorList>
<PublicationTypeList><PublicationType>Retracted Publication</PublicationType></PublicationTypeList></Article></MedlineCitation><PubmedData><ArticleIdList><ArticleId IdType="doi">10.1136/x</ArticleId></ArticleIdList></PubmedData></PubmedArticle></PubmedArticleSet>"""


def test_pubmed(net):
    net.on("esearch", {"esearchresult": {"idlist": ["123"]}})
    net.on("efetch", XML)
    p = pubmed.search("trial")[0]
    assert (p["title"], p["year"], p["doi"], p["abstract"], p["retracted"]) == ("A good trial", 2019, "10.1136/x", "AIM: To test.", True)


def test_pubmed_rejects_entity_attack():
    bomb = '<!DOCTYPE x [<!ENTITY a SYSTEM "file:///etc/passwd">]><PubmedArticleSet>&a;</PubmedArticleSet>'
    assert code(pubmed.parse, bomb) == "service_error"


def test_semantic_scholar_and_zotero(net, monkeypatch):
    net.on("semanticscholar", {"data": [{"paperId": "p", "title": "T", "authors": [{"name": "Jane Doe"}], "year": 2021, "externalIds": {"DOI": "10.1000/Q"}, "journal": None, "publicationTypes": None}]})
    assert semantic_scholar.search("t")[0]["doi"] == "10.1000/q"
    net.on("localhost", requests.ConnectionError())
    assert code(zotero.search, "t") == "network_error"
    monkeypatch.setenv("ZOTERO_API_KEY", "K")
    assert code(zotero.search, "t") == "invalid_input"
    monkeypatch.setenv("ZOTERO_LIBRARY", "users/1")
    net.on("api.zotero.org", [{"data": {"key": "A", "itemType": "thesis", "title": "Z", "creators": [{"creatorType": "author", "lastName": "L", "firstName": "F"}], "date": "May 2017", "university": "U"}}])
    z = zotero.search("t")[0]
    assert z["type"] == "thesis" and z["year"] == 2017 and z["publisher"] == "U"


def test_search_falls_back_and_says_so(net):
    net.on("openalex", status=500)
    net.on("crossref", {"message": {"items": [CR, CR]}})
    r = search.search_papers("memory")
    assert [s["status"] for s in r["sources"]] == ["failed", "ok"] and len(r["papers"]) == 1 and r["duplicates_merged"] == 1
    assert r["search_record"]["sources_answered"] == ["crossref"]


def test_search_input_limits(net):
    assert code(search.search_papers, " ") == "invalid_input" and code(search.search_papers, "x" * 501) == "invalid_input" and not net.calls


def test_verify_doi_statuses(net):
    net.on("crossref", {"message": CR})
    v = citations.verify_doi
    assert v("10.1000/abc", "Attention and Memory", 2020, "Smith")["status"] == "verified"
    assert v("10.1000/abc", "Attention and Memory", 2021, "Smith, J.")["status"] == "verified"
    assert v("10.1000/abc")["status"] == "resolved"
    assert v("10.1000/abc", "Quantum gravity in black holes")["status"] == "mismatch"
    assert v("10.1000/abc", "Attention and Memory", 2020, "Jones")["status"] == "mismatch"
    assert v("nonsense")["status"] == "unverified"
    net.routes = []
    net.on("crossref", {"message": {**CR, "updated-by": [{"type": "retraction", "DOI": "10.1000/r"}]}})
    assert v("10.1000/abc", "Attention and Memory")["status"] == "retracted"


def test_datacite_doi_is_not_called_missing(net):
    net.on("crossref", status=404)
    net.on("doiRA", [{"DOI": "10.5281/zenodo.1", "RA": "DataCite"}])
    net.on("https://doi.org/10.5281", {"type": "dataset", "title": "My data", "author": [{"family": "Doe", "given": "J"}], "issued": {"date-parts": [[2022]]}, "DOI": "10.5281/zenodo.1"})
    r = citations.verify_doi("10.5281/zenodo.1", "My data", 2022, "Doe")
    assert r["status"] == "verified" and r["agency"] == "DataCite"


def test_missing_doi_needs_doi_org_to_say_so(net):
    net.on("crossref", status=404)
    net.on("doiRA", [{"DOI": "10.9999/x", "status": "DOI does not exist"}])
    assert citations.verify_doi("10.9999/x")["status"] == "not_found"
    net.routes = []
    net.on("crossref", status=404)
    net.on("doiRA", status=503)
    assert citations.verify_doi("10.9999/x")["status"] == "unverified"


@pytest.fixture
def csv(tmp_path):
    f = tmp_path / "d.csv"
    f.write_text("g,y\n" + "\n".join(f"{'a' if i % 2 else 'b'},{i * 1.5 + (i % 3)}" for i in range(20)))
    return f


def test_notebook(csv, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # Jupyter runs a notebook in its own folder
    out = tmp_path / "a.ipynb"
    jupyter.write_notebook(csv, [{"test": "t_independent", "params": {"outcome": "y", "group": "g"}}], out)
    nb = json.loads(out.read_text())
    assert nb["nbformat"] == 4 and all(c.get("outputs", []) == [] for c in nb["cells"])
    env = {}
    for c in nb["cells"]:
        if c["cell_type"] == "code":
            exec("".join(c["source"]), env)
    assert str(csv) not in out.read_text(encoding="utf-8") and str(Path.home()) not in out.read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("Rscript"), reason="R is not installed")
def test_r_agrees_with_python(csv):
    import re

    from phdri import stats

    py = stats.run("t_independent", {"outcome": "y", "group": "g"}, path=csv)
    r = rbridge.run("t_independent", {"outcome": "y", "group": "g"}, csv)["output"]
    t, p = re.search(r"t = (-?[\d.]+), df = [\d.]+, p-value = ([\d.e-]+)", r).groups()
    assert abs(float(t) - py["statistic"]["t"]) < 1e-3 and abs(float(p) - py["p"]) < 1e-3


TOOLS = {"search_academic_papers", "get_paper_metadata", "verify_doi", "extract_research_paper", "compare_research_papers", "generate_literature_matrix", "analyse_research_dataset",
         "run_statistical_test", "generate_research_report", "check_thesis_consistency", "manage_research_milestones",
         "run_advanced_model", "run_meta_analysis", "analyse_research_gaps", "read_systematic_review", "read_qualitative_project", "explore_knowledge_graph", "check_grant_application",
         "verify_research_files", "project_dashboard"}


def test_mcp_handshake_over_stdio(csv):
    pytest.importorskip("mcp")
    from mcp import ClientSession, StdioServerParameters, stdio_client

    async def go():
        params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "integrations" / "mcp_server.py")], env={**os.environ, "PHDRI_OFFLINE": "1"}, cwd=csv.parent)
        async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
            await s.initialize()
            tools = (await s.list_tools()).tools
            good = await s.call_tool("run_statistical_test", {"test": "t_independent", "params": {"outcome": "y", "group": "g"}, "path": str(csv)})
            bad = await s.call_tool("extract_research_paper", {"path": "/no/such.pdf"})
            off = await s.call_tool("search_academic_papers", {"query": "x"})
            return tools, *(json.loads(x.content[0].text) for x in (good, bad, off))

    tools, good, bad, off = asyncio.run(asyncio.wait_for(go(), 90))
    assert {t.name for t in tools} >= TOOLS and len(tools) == 40 and all(len(t.description) > 60 for t in tools)
    assert good["ok"] and good["result"]["test"] == "Welch t-test"
    assert bad["error"]["code"] == "file_not_found" and off["error"]["code"] == "offline"


def test_mcp_version_2_tools(tmp_path):
    """Called as plain functions; the handshake test covers the protocol."""
    pytest.importorskip("mcp")
    from integrations import mcp_server as M
    from phdri import kgraph, qualitative, sysreview

    data = ROOT / "tests" / "data"
    ok = lambda r: r["result"] if r["ok"] else pytest.fail(str(r["error"]))
    code = lambda r: r["error"]["code"]
    r = ok(M.run_advanced_model("cox", {"time": "time", "event": "event", "predictors": ["x"]}, str(data / "synthetic.csv")))
    assert "coxph" in r["r_code"]
    assert ok(M.run_meta_analysis("RR", str(data / "bcg.csv")))["k"] == 13
    ev = {"question": "remote work", "search_log": [{"database": "Scopus", "query": "a", "date": "2026-05-01", "hits": 3}],
          "studies": [{"id": i, "title": i, "year": 2020, "checked_by": "R", "method": ["survey"], "population": ["nurses"], "limitations": [], "findings": []} for i in ("S1", "S2")]}
    assert "gaps" in ok(M.analyse_research_gaps(ev))
    proj = tmp_path / "p"
    proj.mkdir()
    ok(M.manage_research_milestones(str(proj), "student", "init", {"title": "T"}))
    q = ok(M.manage_research_milestones(str(proj), "student", "add", {"type": "question", "data": {"text": "Why?"}}))["id"]
    assert code(M.manage_research_milestones(str(proj), "student", "update", {"id": q, "data": {"text": "How?"}})) == "reason_required"
    assert ok(M.manage_research_milestones(str(proj), "student", "history", {"id": q}))["changes"] == []
    d = ok(M.project_dashboard(str(proj), "student", output_path=str(tmp_path / "d.html")))
    assert d["questions"]["recorded"] == 1 and d["chapters"] is None and (tmp_path / "d.html").exists()
    sysreview.init(proj, {"title": "R", "question": "Does shade help?", "reviewers": ["Ann", "Bo"], "criteria": [{"id": "I1", "kind": "include", "text": "people"}, {"id": "E1", "kind": "exclude", "text": "animals"}]})
    for v in ("status", "conflicts", "prisma", "extraction_differences", "history"):
        ok(M.read_systematic_review(str(proj), v))
    qualitative.init(proj, "Interviews")
    ok(M.read_qualitative_project(str(proj)))
    for v in ("codebook", "trace", "saturation"):
        r = M.read_qualitative_project(str(proj), v)
        assert r["ok"] or code(r) == "no_data"
    (tmp_path / "r.json").write_text(json.dumps([{"id": "a", "title": "Shade and heat", "authors": ["Rao, A"], "year": 2020, "topics": ["heat"]}, {"id": "b", "title": "Water and heat", "authors": ["Rao, A"], "year": 2021, "topics": ["heat"]}]))
    kgraph.build([str(tmp_path / "r.json")], str(tmp_path / "g.json"))
    for v in ("summary", "collaboration", "communities", "central", "themes", "contradictions"):
        ok(M.explore_knowledge_graph(str(tmp_path / "g.json"), v))
    assert code(M.explore_knowledge_graph(str(tmp_path / "g.json"), "related")) == "no_citations"
    assert code(M.explore_knowledge_graph(str(tmp_path / "g.json"), "path", "a")) == "invalid_input"
    assert code(M.check_grant_application("budget", {})) != "internal_error" and code(M.verify_research_files(str(proj))) != "internal_error"


def test_mcp_file_tools(tmp_path, make_pdf):
    """The tools that write files or hold state, over a real connection."""
    pytest.importorskip("mcp")
    from mcp import ClientSession, StdioServerParameters, stdio_client

    pdf, md, proj = make_pdf(), tmp_path / "t.md", str(tmp_path / "proj")
    md.write_text("# Chapter 1 Introduction\nThe value is TODO.\n", encoding="utf-8")
    ledger = {"claims": [{"id": "C1", "type": "evidence", "text": "Recall improved by 12.5%.", "source": {"document": "paper.pdf", "page": 1}}]}
    calls = [
        ("generate_literature_matrix", {"folder": str(pdf.parent), "output_path": str(tmp_path / "out" / "m.xlsx")}),
        ("compare_research_papers", {"paths": [str(pdf), str(pdf)]}),
        ("generate_research_report", {"spec": {"title": "R", "sections": [{"heading": "F", "claims": ["C1"]}], "ledger": ledger}, "output_path": str(tmp_path / "r.docx")}),
        ("check_thesis_consistency", {"files": [str(md)]}),
        ("manage_research_milestones", {"project_dir": proj, "role": "student", "action": "init", "details": {"title": "P"}}),
        ("manage_research_milestones", {"project_dir": proj, "role": "student", "action": "add", "details": {"type": "milestone", "data": {"title": "M"}}}),
        ("manage_research_milestones", {"project_dir": proj, "role": "student", "action": "update", "details": {"id": "M1", "data": {"status": "approved"}}}),
        ("manage_research_milestones", {"project_dir": proj, "role": "supervisor", "action": "report"}),
    ]

    async def go():
        params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "integrations" / "mcp_server.py")], env={**os.environ, "PHDRI_OFFLINE": "1"})
        async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
            await s.initialize()
            return [json.loads((await s.call_tool(n, a)).content[0].text) for n, a in calls]

    out = asyncio.run(asyncio.wait_for(go(), 90))
    assert [o["ok"] for o in out] == [True] * 6 + [False, True], out
    assert (tmp_path / "out" / "m.xlsx").exists() and (tmp_path / "r.docx").exists()
    assert "TODO" in str(out[3]) and out[6]["error"]["code"] == "permission_denied"


def test_mcp_starts_without_optional_packages(tmp_path):
    pytest.importorskip("mcp")
    import subprocess

    script = f"import sys\nfor m in ('pandas','numpy','scipy','requests','pypdfium2','yaml','matplotlib'): sys.modules[m] = None\nimport runpy; g = runpy.run_path({str(ROOT / 'integrations' / 'mcp_server.py')!r}); print(g['analyse_research_dataset'](__file__)['error']['code'])"
    f = tmp_path / "s.py"
    f.write_text(script)
    r = subprocess.run([sys.executable, str(f)], capture_output=True, text=True)
    assert r.stdout.strip() == "missing_dependency", r.stderr[-500:]


def test_mcp_config():
    cfg = json.loads((ROOT / ".mcp.json").read_text())["mcpServers"]["phd-research"]
    assert cfg["args"] == ["${CLAUDE_PLUGIN_ROOT}/integrations/mcp_server.py"]
    assert all(v == "1" or v == f"${{{k}:-}}" for k, v in cfg["env"].items())


def test_pubmed_year_in_compact_xml():
    """Real replies put no space between date parts; found by the live check."""
    from integrations.pubmed import parse

    x = ("<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>1</PMID><Article><Journal><JournalIssue><PubDate>{}</PubDate></JournalIssue><Title>J</Title></Journal>"
         "<ArticleTitle>T.</ArticleTitle></Article></MedlineCitation></PubmedArticle></PubmedArticleSet>")
    assert parse(x.format("<Year>1953</Year><Month>Apr</Month><Day>25</Day>"))[0]["year"] == 1953
    assert parse(x.format("<MedlineDate>1998 Dec-1999 Jan</MedlineDate>"))[0]["year"] == 1998
    assert parse(x.format(""))[0]["year"] is None
