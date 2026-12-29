"""Structured extraction and comparison of research papers.

Extraction uses headings and patterns, so every field is a draft with a page number, to be checked by a reader.
"""
from __future__ import annotations

import re

from .common import PhdriError, check_path, need
from .documents import SUPPORTED, load

SECTIONS = {
    "abstract": r"abstract|summary|executive summary",
    "introduction": r"introduction|background(?: and motivation)?",
    "related_work": r"related works?|literature review|review of (?:the )?literature|theoretical (?:background|framework)|prior work",
    "methods": r"(?:research |materials and |study )?(?:methods?|methodology|materials)(?: and (?:materials|methods|data|design))?|research design|experimental (?:setup|design|section|procedure)|proposed (?:method|approach|system)|data and methods",
    "results": r"results?|findings|results and (?:discussion|analysis)|experiments?|experimental results|evaluation|analysis",
    "discussion": r"(?:general )?discussion(?: and (?:conclusions?|implications))?",
    "limitations": r"(?:study )?limitations?(?: and (?:future (?:work|research|directions)|strengths))?|strengths and limitations|threats to validity",
    "conclusion": r"(?:summary and )?conclusions?(?: and (?:future (?:work|directions)|recommendations|outlook))?|concluding remarks",
    "references": r"references|bibliography|works cited|literature cited",
}
_HEAD = re.compile(r"^\s*#*\s*(?:(?:section\s+)?(?:\d+(?:\.\d+)*|[IVX]+)[.)]?\s+)?(" +
                   "|".join(f"(?P<{k}>{v})" for k, v in SECTIONS.items()) + r")\s*(?::|\.|—|–|-|$)\s*(?P<rest>.*)$", re.I)

DESIGNS = {
    "randomised controlled trial": r"randomi[sz]ed(?:,? (?:double|single)[- ]blind(?:ed)?,?)?(?: (?:controlled|clinical))+ trial|\bRCT\b",
    "systematic review": r"systematic(?: literature)? review|PRISMA",
    "meta-analysis": r"meta-?analy(?:sis|tic)",
    "scoping review": r"scoping review",
    "cohort": r"cohort study|prospective cohort|retrospective cohort",
    "case-control": r"case[- ]control",
    "cross-sectional survey": r"cross-sectional|questionnaire survey|online survey|survey of \d+",
    "quasi-experiment": r"quasi-?experiment|difference-in-differences|regression discontinuity",
    "experiment": r"\b(?:laboratory|controlled|field|lab) experiments?\b|between-subjects|within-subjects",
    "case study": r"case stud(?:y|ies)",
    "interviews": r"semi-structured interview|in-depth interview|focus groups?",
    "ethnography": r"ethnograph\w+|participant observation",
    "grounded theory": r"grounded theory",
    "thematic analysis": r"thematic analysis",
    "phenomenology": r"phenomenolog\w+",
    "simulation": r"simulation(?:s| study| model)|monte carlo|finite element|computational fluid",
    "machine learning": r"neural network|deep learning|machine learning|transformer|random forest|support vector",
    "archival or textual": r"archival (?:research|sources?|material)|close reading|hermeneutic|discourse analysis",
    "formal or theoretical": r"\b(?:theorem|lemma|corollary)\b|we prove that",
}
_LIMIT = re.compile(r"limitations?\b|\bshortcoming|threats? to validity|caution (?:is|should)|cannot be generali[sz]ed|small sample|"
                    r"\bdid not (?:control|account|consider|measure)|future (?:work|research|studies) (?:should|could|will|may|is needed)", re.I)
_CONTRIB = re.compile(r"\b(?:we|this (?:paper|study|article|work|thesis)|the (?:main|key) contributions?)\b[^.]{0,60}\b(?:propos\w+|introduc\w+|"
                      r"present\w*|contribut\w+|develop\w*|demonstrat\w+|show\w*|provid\w+|argu\w+)\b", re.I)
_RESULT = re.compile(r"\bp\s*[<=>≤]\s*0?\.\d+|\b\d+(?:\.\d+)?\s?%|95\s?% CI|\b(?:r|β|OR|HR|RR|F1|AUC|R2|R²|d)\s*=\s*-?\d|significant(?:ly)?"
                     r"|\bwe (?:find|found)\b|\b(?:identified|revealed|yielded) (?:\w+ ){0,2}themes\b|\bthemes? (?:\w+ ){0,3}(?:emerged|identified|developed)", re.I)
_DATASET = re.compile(r"(?:\b(?:the\s+)?((?:[A-Z][\w-]+\s?){1,5})\s+(?:data ?set|corpus|database|cohort|benchmark)\b)|(?:data ?sets?\s*(?:used|:)[^.]{0,120})")
_DATAURL = re.compile(r"(?:https?://)?(?:www\.)?(?:zenodo\.org|figshare\.com|osf\.io|github\.com|kaggle\.com|datadryad\.org|huggingface\.co|dataverse\.\w+)/[^\s)\],;]+", re.I)
_DOI = re.compile(r"\b10\.\d{4,9}/[^\s\"<>]+", re.I)


def split_sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\b(e\.g|i\.e|et al|Fig|Eq|vs|cf|Dr|Prof|No|approx|Tab|Sec|Ref)\.\s", lambda m: m[1] + ".\u0001", text)
    return [s.replace("\u0001", " ").strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z(\[“\"])", text) if s.strip()]


def sections(doc: dict) -> dict:
    """Split into named sections: {name: [(page, line)]}."""
    out, current = {"front": []}, "front"
    for pg in doc["pages"]:
        for line in pg["text"].split("\n"):
            m = _HEAD.match(line) if len(line) < 400 else None
            if m:
                name, rest = next(k for k in SECTIONS if m[k]), m["rest"].strip()
                # A heading is a short line; only "Abstract" commonly runs into its paragraph.
                if not rest or (name == "abstract" and current == "front") or (len(rest) < 40 and line.strip()[:1] in "#0123456789"):
                    if current == "references" and name not in ("references",):
                        continue
                    current = name
                    out.setdefault(current, [])
                    if rest:
                        out[current].append((pg["page"], rest))
                    continue
            if current != "references" and re.match(r"^\s*(?:key ?words?|index terms)\b", line, re.I) and current == "abstract":
                current = "after_abstract"
                out.setdefault(current, [])
            out[current].append((pg["page"], line))
    return out


def _text(lines) -> str:
    return re.sub(r"\s+", " ", " ".join(l for _, l in lines)).strip()


def _hits(secs: dict, names: list[str], rx, limit: int = 6) -> list[dict]:
    """Sentences matching rx, with the page each starts on."""
    out, seen = [], set()
    for name in names:
        by_page: dict = {}
        for page, line in secs.get(name, []):
            by_page.setdefault(page, []).append(line)
        for page, lines in by_page.items():
            for s in split_sentences(" ".join(lines)):
                if rx.search(s) and 20 < len(s) < 700 and s not in seen:
                    seen.add(s)
                    out.append({"text": s, "page": page, "section": name})
                    if len(out) >= limit:
                        return out
    return out


def _largest_text(path) -> str | None:
    """The largest type in the upper part of page 1 is usually the title, even when it spans several lines."""
    try:
        pdfplumber = need("pdfplumber")
        with pdfplumber.open(path) as pdf:
            page = pdf.pages[0]
            words = [w for w in page.extract_words(extra_attrs=["size"]) if w["top"] < page.height * .6 and any(c.isalpha() for c in w["text"])]
    except Exception:  # a layout failure only costs this hint
        return None
    for size in sorted({round(w["size"], 1) for w in words}, reverse=True)[:3]:
        line = " ".join(w["text"] for w in words if abs(w["size"] - size) < .3)
        if 3 <= len(line.split()) <= 40 and len(line) > 15:
            others = [w["size"] for w in words if w["size"] < size - .3]
            return line if others else None
    return None


def _title(doc: dict, secs: dict, path=None) -> str | None:
    front = [l.strip() for _, l in secs["front"] if l.strip()]
    skip = re.compile(r"^(?:arxiv|doi|https?:|vol|issn|journal|received|accepted|©|copyright|original (?:article|research)|research article|\d+$)|@", re.I)
    lines = [l.lstrip("# ") for l in front[:15] if not skip.search(l) and len(l) > 8]
    meta = (doc["metadata"].get("Title") or "").strip()
    if len(meta) > 15 and not re.search(r"\.(docx?|pdf|tex|indd)$|^untitled|^microsoft word", meta, re.I):
        return meta
    if doc["type"] == "pdf" and path and (big := _largest_text(path)):
        return big[:300]
    if not lines:
        return None
    title = lines[0]
    if len(lines) > 1 and (title.endswith((":", "-", " of", " for", " in", " and", " the", " a", " on", " with")) or lines[1][:1].islower()):
        title += " " + lines[1]
    return title[:300]


def analyse(path, ocr: str = "auto", lang: str = "eng") -> dict:
    """Draft a structured record of one paper."""
    doc = load(path, ocr=ocr, lang=lang)
    if not any(pg["text"].strip() for pg in doc["pages"]):
        raise PhdriError("no_text", f"No text could be read from '{doc['file']}'.", "If it is a scan, install Tesseract and try ocr=always.")
    secs = sections(doc)
    body = [k for k in secs if k != "references"]
    whole = " ".join(_text(secs[k]) for k in body)
    abstract = _text(secs.get("abstract", [])) or None
    designs = []
    method_text = " ".join(_text(secs.get(k, [])) for k in ("abstract", "methods")) or whole
    for name, rx in DESIGNS.items():
        n = len(re.findall(rx, method_text, re.I))
        if n:
            designs.append({"design": name, "mentions": n})
    designs.sort(key=lambda d: -d["mentions"])
    sizes, seen = [], set()
    rx_n = re.compile(r"\b[nN]\s*=\s*(\d[\d,]*)|\b(\d[\d,]*)\s+(?:adult |female |male |healthy |eligible )?(participants|patients|respondents|subjects|students|interviews|interviewees|"
                      r"samples|firms|images|records|households|teachers|studies)\b"
                      r"|\b(?:interviewed|surveyed|recruited|enrolled|sampled)\s+(?:a total of\s+)?(\d[\d,]*)\s+([a-z-]+(?:\s+[a-z-]+)?)")
    for k in [x for x in ("abstract", "methods", "results") if x in secs] or body:
        for page, line in secs[k]:
            for m in rx_n.finditer(line):
                value = int((m[1] or m[2] or m[4]).replace(",", ""))
                unit = m[3] or m[5]
                if value > 1 and (value, unit) not in seen:
                    seen.add((value, unit))
                    sizes.append({"n": value, "unit": unit, "page": page, "section": k})
    dois = [d.rstrip(".,;)]") for d in _DOI.findall(_text(secs["front"]) + " " + (abstract or "") + " " + (doc["metadata"].get("Subject") or ""))]
    urls = sorted(set(u.rstrip(".") for u in _DATAURL.findall(whole)))
    datasets = [h for h in _hits(secs, body, _DATASET, 6)]
    methods = _text(secs.get("methods", []))
    ref_lines = _text(secs.get("references", []))
    record = {
        "file": doc["file"], "sha256": doc["sha256"], "title": _title(doc, secs, check_path(path)), "doi": dois[0] if dois else None,
        "abstract": abstract, "designs": designs[:5], "sample_sizes": sizes[:10],
        "methods_excerpt": methods[:1500] or None, "datasets": datasets, "data_links": urls,
        "results": _hits(secs, ["abstract", "results", "conclusion"], _RESULT, 8),
        "contributions": _hits(secs, ["abstract", "introduction", "conclusion"], _CONTRIB, 5),
        "limitations": _hits(secs, ["limitations", "discussion", "conclusion"], _LIMIT, 8) or
                       ([{"text": _text(secs["limitations"])[:700], "page": secs["limitations"][0][0], "section": "limitations"}]
                        if _text(secs.get("limitations", [])) else []),
        "reference_count_estimate": len(re.findall(r"\b(?:19|20)\d{2}[a-z]?\b", ref_lines)) if ref_lines else None,
        "sections_found": [k for k in secs if k not in ("front", "after_abstract") and secs[k]],
        "warnings": doc["warnings"], "injection_flags": doc["injection_flags"],
    }
    record["not_found"] = [k for k in ("title", "doi", "abstract", "designs", "sample_sizes", "methods_excerpt", "datasets", "results", "limitations") if not record[k]]
    record["status"] = "draft_unverified"
    record["note"] = "Pattern-based draft. Check each field on the cited page. 'not_found' means the tool found nothing, not that the paper omits it."
    return record


def batch(folder, ocr: str = "auto", limit: int = 200) -> dict:
    """Analyse every supported paper in a folder. One bad file does not stop the rest."""
    d = check_path(folder)
    if not d.is_dir():
        raise PhdriError("not_a_folder", f"'{d}' is not a folder.")
    files = sorted(f for f in d.iterdir() if f.suffix.lower() in SUPPORTED - {".csv", ".tsv", ".xlsx"} and not f.name.startswith((".", "~$")))
    records, failures, seen = [], [], {}
    for f in files[:limit]:
        try:
            r = analyse(f, ocr=ocr)
        except PhdriError as exc:
            failures.append({"file": f.name, **exc.as_dict()})
            continue
        if r["sha256"] in seen:
            failures.append({"file": f.name, "code": "duplicate_file", "message": f"Identical to {seen[r['sha256']]}.", "hint": ""})
            continue
        seen[r["sha256"]] = f.name
        records.append(r)
    return {"records": records, "failures": failures, "found": len(files), "analysed": len(records),
            "skipped_over_limit": max(0, len(files) - limit)}


def matrix_rows(records: list[dict]) -> list[dict]:
    first = lambda xs: xs[0]["text"] if xs else None
    return [{
        "File": r["file"], "Title": r["title"], "DOI": r["doi"],
        "Design (draft)": "; ".join(d["design"] for d in r["designs"][:3]) or "not found",
        "Sample (draft)": "; ".join(f"n={s['n']}" + (f" {s['unit']}" if s["unit"] else "") for s in r["sample_sizes"][:3]) or "not found",
        "Data": "; ".join(r["data_links"]) or first(r["datasets"]) or "not found",
        "Main result (draft)": first(r["results"]) or "not found",
        "Limitation (draft)": first(r["limitations"]) or "not found",
        "Checked by reader": "no",
    } for r in records]


def compare(paths: list) -> dict:
    if len(paths) < 2:
        raise PhdriError("invalid_input", "Comparison needs at least two papers.")
    records = [analyse(p) for p in paths]
    names = [{d["design"] for d in r["designs"]} for r in records]
    return {"matrix": matrix_rows(records), "shared_designs": sorted(set.intersection(*names)),
            "distinct_designs": {r["file"]: sorted(n - set.union(*(m for j, m in enumerate(names) if j != i))) for i, (r, n) in enumerate(zip(records, names))},
            "records": records,
            "note": "Studies with different populations, measures or designs may not be directly comparable. Judge this before contrasting their results."}
