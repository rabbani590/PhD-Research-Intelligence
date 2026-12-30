"""Build a research report whose evidence is traceable to a claim ledger."""
from __future__ import annotations

import re

from . import __version__
from .common import PhdriError, check_path, now, sha256, validate, write_atomic
from .integrity import SIMULATED, check_claims, overclaim_flags
from .writer import _runs

_NUMBER = re.compile(r"\bp\s*[<=>]\s*0?\.\d+|\b\d+(?:\.\d+)?\s?%|\b(?:n|N|r|t|F|d|OR|HR|RR|M|SD|χ2|R2)\s*=\s*-?\d|\b\d+\.\d+\b")


_PLACE = r"(?:sections?|sect?s?\.|chapters?|chaps?\.|§§?|figures?|figs?\.?|tables?|tabs?\.|appendix|appendices|equations?|eqs?\.?|parts?|steps?)"
_UNIT = r"(?!\s*(?:%|percent|per\s?cent|points?|million|billion|thousand|times|fold|[km]?g|[kmc]?m|m?s|hours?|days?|weeks?|months?|years?|mJ|m?V|m?A)\b|\s?%)"
_SECTION = re.compile(rf"(?:\b|(?=§)){_PLACE}\s*[A-Z]?\d+(?:\.\d+)+(?:(?:\s*,\s*|\s*,?\s+(?:and|or|to)\s+|\s*[–-]\s*|\s*&\s*)(?=[A-Z]?\d+(?:\.\d+)+(?:\s*,|\s+(?:and|or|to)\s+\d|\s*[–-]|\s+[a-z]|[.;:)]|$))[A-Z]?\d+(?:\.\d+)+{_UNIT})*", re.I)
_HEADING = re.compile(rf"^\s*\d+(?:\.\d+)+\.?{_UNIT}\s+[A-Z][^.!?=%]*$", re.I)


def number(text: str):
    """The first numeric result in a text. Numbers of sections, chapters, figures and tables are places and not results."""
    if len(text.split()) <= 12 and re.match(r"\s*[\d.]+\s+[A-Z]", text) and _HEADING.match(text):
        text = re.sub(r"^\s*[\d.]+", "", text)
    return _NUMBER.search(_SECTION.sub(" ", text))


def _caption(text: str) -> str:
    """A caption without the number that a user typed, because the report numbers it."""
    return re.sub(r"^\s*(?:table|tab\.|figure|fig\.?)\s*[A-Z]?\d+(?:[.-]\d+)*\s*(?:[.:–—-]\s*|(?-i:(?=[A-Z])))", "", text, flags=re.I) or text


def _locator(c):
    s = c.get("source") or {}
    if c["type"] == "interpretation":
        return "interpretation of " + ", ".join(c.get("based_on", []))
    if not s:
        return c["type"]
    main = ("doi:" + s["doi"]) if s.get("doi") else s.get("document") or s.get("url") or s.get("archive") or f"dataset {s.get('dataset_sha256', '')[:12]}"
    return ", ".join(filter(None, [main, f"p. {s['page']}" if s.get("page") else None, s.get("section"), s.get("test")]))


def build(spec: dict, out) -> dict:
    validate(spec, "report")
    dst = check_path(out, must_exist=False)
    if dst.suffix.lower() not in (".md", ".docx"):
        raise PhdriError("bad_format", "Reports are written as .md or .docx.")
    if dst.exists():
        raise PhdriError("would_overwrite", f"'{dst.name}' already exists.", "Choose a new file name.")
    claims = {c["id"]: c for c in (spec.get("ledger") or {}).get("claims", [])}
    check = check_claims(spec["ledger"]) if claims else None
    used = [i for s in spec["sections"] for i in s.get("claims", [])]
    absent = [i for i in used if i not in claims]
    if absent:
        raise PhdriError("unknown_claim", f"Claim(s) {absent} are not in the ledger.")
    broken = [p for p in (check or {}).get("problems", []) if p["id"] in used and "source" in p["problem"] and "document source" not in p["problem"]]
    if broken:
        raise PhdriError("unsourced_evidence", "Evidence without a source cannot go in the report: " + ", ".join(p["id"] for p in broken), "Add the source, or change the claim to an assumption.")
    warnings = [{"claim": p["id"], "problem": p["problem"]} for p in (check or {}).get("problems", []) if p["id"] in used]
    loose = []
    for s in spec["sections"]:
        for par in s.get("paragraphs", []):
            warnings += [{"section": s["heading"], "problem": f["kind"], "excerpt": f["excerpt"], "fix": f["fix"]} for f in overclaim_flags(par)]
            m = number(par)
            if m and "ILLUSTRATIVE" not in par:
                loose.append(f"{s['heading']}: '{m[0]}'")
    if loose:
        raise PhdriError("unsourced_number", "Paragraphs contain numeric results outside the claim ledger: " + "; ".join(loose[:8]),
                         "Move each result into the ledger with its source, or mark the paragraph ILLUSTRATIVE if the number is an invented example. SIMULATED results are results: they need the run or file that they come from.")
    figs = {s["figure"]: check_path(s["figure"]) for s in spec["sections"] if s.get("figure")}
    prov = [f"Generated {now()} by PhD Research Intelligence {__version__}.",
            f"Claims used: {len(used)} (" + ", ".join(f"{sum(claims[i]['type'] == t for i in used)} {t}" for t in ("evidence", "interpretation", "assumption", "suggestion")) + ").",
            "Traceability was checked. Whether each source supports its claim was not."]
    if sim := [i for i in dict.fromkeys(used) if SIMULATED.search(claims[i]["text"])]:
        prov.append(f"Simulated results: {', '.join(sim)}. They come from a model and are not observations.")
    prov += [f"Figure {p.name}: SHA-256 {sha256(p)[:16]}." for p in figs.values()]
    prov += [f"Not checked: {x}" for x in spec.get("not_checked", [])] + [f"Open problem: {w.get('claim') or w.get('section')}: {w['problem']}" for w in warnings]
    (_md if dst.suffix.lower() == ".md" else _docx)(spec, claims, figs, prov, dst)
    return {"file": str(dst), "claims_used": used, "unused_claims": [i for i in claims if i not in used], "warnings": warnings}


def _md(spec, claims, figs, prov, dst):
    L = [f"# {spec['title']}", ""] + ([spec["author"], ""] if spec.get("author") else [])
    n_t = n_f = 0
    for s in spec["sections"]:
        L += [f"## {s['heading']}", ""]
        for p in s.get("paragraphs", []):
            L += [p, ""]
        for i in s.get("claims", []):
            L += [f"- {claims[i]['text']} [{i}: {_locator(claims[i])}]"]
        if s.get("claims"):
            L += [""]
        if s.get("table"):
            n_t += 1
            t, esc = s["table"], lambda v: ("" if v is None else str(v)).replace("|", "\\|").replace("\n", " ")
            L += [f"Table {n_t}. {_caption(t.get('caption', s['heading']))}", "", "| " + " | ".join(map(esc, t["columns"])) + " |", "|" + "---|" * len(t["columns"])]
            L += ["| " + " | ".join(map(esc, r)) + " |" for r in t["rows"]] + [""]
        if s.get("figure"):
            n_f += 1
            f = figs[s["figure"]]
            link = f.relative_to(dst.parent).as_posix() if dst.parent in f.parents else f.as_posix()
            cap = _caption(s.get("figure_caption", s["heading"]))
            L += [f"![{cap}](<{link}>)", "", f"Figure {n_f}. {cap}", ""]
    if spec.get("references"):
        L += ["## References", ""] + [x for r in spec["references"] for x in (r, "")]
    L += ["## Provenance", ""] + [f"- {p}" for p in prov] + [""]
    write_atomic(dst, "\n".join(L))


def _docx(spec, claims, figs, prov, dst):
    from .common import need

    docx = need("docx", "python-docx")
    d = docx.Document()
    d.core_properties.title = spec["title"]
    d.core_properties.author = spec.get("author", "")
    d.add_heading(spec["title"], 0)
    if spec.get("author"):
        d.add_paragraph(spec["author"])
    n_t = n_f = 0
    for s in spec["sections"]:
        d.add_heading(s["heading"], 1)
        for p in s.get("paragraphs", []):
            _runs(d.add_paragraph(), p)
        for i in s.get("claims", []):
            p = d.add_paragraph(style="List Bullet")
            _runs(p, claims[i]["text"])
            p.add_run(f" [{i}: {_locator(claims[i])}]").italic = True
        if s.get("table"):
            n_t += 1
            t = s["table"]
            d.add_paragraph(f"Table {n_t}. {_caption(t.get('caption', s['heading']))}", style="Caption")
            g = d.add_table(1, len(t["columns"]), style="Table Grid")
            for c, h in zip(g.rows[0].cells, t["columns"]):
                c.paragraphs[0].add_run(h).bold = True
            for r in t["rows"]:
                for c, v in zip(g.add_row().cells, r):
                    c.text = "" if v is None else str(v)
        if s.get("figure"):
            n_f += 1
            f = figs[s["figure"]]
            if f.suffix.lower() not in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"):
                raise PhdriError("bad_format", f"Word reports cannot embed '{f.suffix}' figures.", "Use the PNG version.")
            d.add_picture(str(f), width=docx.shared.Cm(15))
            d.add_paragraph(f"Figure {n_f}. {_caption(s.get('figure_caption', s['heading']))}", style="Caption")
    if spec.get("references"):
        d.add_heading("References", 1)
        for r in spec["references"]:
            _runs(d.add_paragraph(), r)
    d.add_heading("Provenance", 1)
    for p in prov:
        d.add_paragraph(p, style="List Bullet")
    dst.parent.mkdir(parents=True, exist_ok=True)
    d.save(str(dst))
