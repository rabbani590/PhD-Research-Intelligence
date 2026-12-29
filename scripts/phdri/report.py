"""Build a research report whose evidence is traceable to a claim ledger."""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import __version__
from .common import PhdriError, check_path, now, sha256, validate, write_atomic
from .integrity import check_claims, overclaim_flags

_NUMBER = re.compile(r"\bp\s*[<=>]\s*0?\.\d+|\b\d+(?:\.\d+)?\s?%|\b(?:n|N|r|t|F|d|OR|HR|RR|M|SD|χ2|R2)\s*=\s*-?\d|\b\d+\.\d+\b")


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
            m = _NUMBER.search(par)
            if m and "ILLUSTRATIVE" not in par:
                loose.append(f"{s['heading']}: '{m[0]}'")
    if loose:
        raise PhdriError("unsourced_number", "Paragraphs contain numeric results outside the claim ledger: " + "; ".join(loose[:8]),
                         "Move each result into the ledger with its source, or mark the paragraph ILLUSTRATIVE.")
    figs = {s["figure"]: check_path(s["figure"]) for s in spec["sections"] if s.get("figure")}
    prov = [f"Generated {now()} by PhD Research Intelligence {__version__}.",
            f"Claims used: {len(used)} (" + ", ".join(f"{sum(claims[i]['type'] == t for i in used)} {t}" for t in ("evidence", "interpretation", "assumption", "suggestion")) + ").",
            "Traceability was checked. Whether each source supports its claim was not."]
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
            L += [f"Table {n_t}. {t.get('caption', s['heading'])}", "", "| " + " | ".join(map(esc, t["columns"])) + " |", "|" + "---|" * len(t["columns"])]
            L += ["| " + " | ".join(map(esc, r)) + " |" for r in t["rows"]] + [""]
        if s.get("figure"):
            n_f += 1
            f = figs[s["figure"]]
            link = f.relative_to(dst.parent).as_posix() if dst.parent in f.parents else f.as_posix()
            cap = s.get("figure_caption", s["heading"])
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
            d.add_paragraph(p)
        for i in s.get("claims", []):
            p = d.add_paragraph(claims[i]["text"], style="List Bullet")
            p.add_run(f" [{i}: {_locator(claims[i])}]").italic = True
        if s.get("table"):
            n_t += 1
            t = s["table"]
            d.add_paragraph(f"Table {n_t}. {t.get('caption', s['heading'])}", style="Caption")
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
            d.add_paragraph(f"Figure {n_f}. {s.get('figure_caption', s['heading'])}", style="Caption")
    if spec.get("references"):
        d.add_heading("References", 1)
        for r in spec["references"]:
            d.add_paragraph(r)
    d.add_heading("Provenance", 1)
    for p in prov:
        d.add_paragraph(p, style="List Bullet")
    dst.parent.mkdir(parents=True, exist_ok=True)
    d.save(str(dst))
