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


_THINGS = (r"nodes|sensors?|devices|boards|microcontrollers|robots|vehicles|batteries|cells|machines|beams|coupons|specimens|plots|fields|farms|sites|stations|wells|catchments|lakes|rivers|trees|plants|seedlings|leaves|"
           r"mice|rats|animals|cows|birds|fish|insects|larvae|colonies|isolates|strains|genomes|sequences|cultures|soils?|cores|buildings|houses|rooms|wards|clinics|hospitals|schools|classes|classrooms|universities|villages|cities|districts|countries|companies|"
           r"texts|letters|novels|poems|manuscripts|documents|newspapers|articles|papers|reviews|posts|tweets|recordings|scans|videos|sentences|programs|projects|repositories|stars|galaxies|crystals|films|samples")
_SAMPLE = re.compile(rf"(?<![\d.,/-])(\d[\d,]*)\s+((?:(?!(?:days?|hours?|minutes?|seconds?|weeks?|months?|years?|times|points?|percent|per|of|in|to|and|or|the|from|for|with|on|at|by|were|was|kg|g|mg|cm|mm|m|km|ml|l)\b)[A-Za-z][\w-]*\s+){{0,2}}(?:{_THINGS}))\b")
_NOT_COUNT = re.compile(r"(?:\b(?:figs?\.?|figures?|tables?|sections?|chapters?|eqs?\.?|equations?|appendix|versions?|types?|classes|levels?|steps?|no\.|page|pp?\.)\s*|[<>=±]\s*)$", re.I)


_ABS = re.compile(r"^\W{0,3}(?:a\s?b\s?s\s?t\s?r\s?a\s?c\s?t|summary)\b\*{0,2}(?:\s*(?:[:.|—–-]|$)\s*|\s+(?=[A-Z]))(?P<rest>.*)$", re.I)
_LABEL = r"background(?: and (?:purpose|objectives?|aims?))?|objectives?|aims?|purpose|importance|context|introduction|rationale|significance"
_PART = re.compile(rf"^(?:{_LABEL})(?:\s*[:.]\s*|\s+)(?=[\"A-Z0-9]).{{25,}}|^(?:BACKGROUND|OBJECTIVES?|AIMS?|PURPOSE|IMPORTANCE)$", re.I)
_ABS_END = re.compile(r"^\W{0,3}(?:key ?(?:words?|points|messages|findings)|index terms|abbreviations?|ccs concepts|graphical abstract|citation|how to cite|correspondence|\*? ?corresponding|received|accepted|published|"
                      r"copyright|©|open access|this is an open|this article is|academic editor|edited by|main text)\b|^©|^(?:\d\.?|I\.?)?\s*(?:introduction|background)$|^\d\.?\s+[A-Z][A-Za-z ]{3,40}$", re.I)
_NOT_PROSE = re.compile(r"@|https?://|\b(?:university|department|institute|hospital|school of|faculty|college|copyright|licen[cs]e|correspondence|received|accepted|editor|reviewed|journal|vol\.|e-?mail|competing interests?)\b|©", re.I)


def _abstract(doc: dict) -> list[tuple[int, str]]:
    """The abstract's lines. Publishers label it, label only its parts, or print it as an unmarked paragraph."""
    lines = [(pg["page"], l.strip()) for pg in doc["pages"][:3] for l in pg["text"].split("\n") if l.strip()]
    first, start, labelled = [l for l in lines if (l[0] or 1) <= 2], None, False
    for i, (_, l) in enumerate(first):
        m = _ABS.match(l)
        if m and (not m["rest"] or m["rest"][:1].isupper() or not m["rest"][:1].isalpha()):
            start, labelled = i, True
            lines[i] = (lines[i][0], m["rest"])
            break
    if start is None:
        start = next((i for i, (_, l) in enumerate(first) if _PART.match(l)), None)
    prose = lambda l: len(l) >= 45 and sum(c.islower() or c == " " for c in l) >= .75 * len(l) and not _NOT_PROSE.search(l)
    unmarked = start is None
    if unmarked:  # five lines of running text in a row, before the introduction
        page1 = [l for p, l in lines if p == lines[0][0]] if lines else []
        start = next((i for i in range(len(page1) - 4) if all(prose(l) for l in page1[i:i + 5])), None)
        head = next((i for i, l in enumerate(page1) if re.match(r"^(?:\d\.?\s*)?introduction\b", l, re.I)), None)
        if start is None or not page1[start][:1].isupper() or (head is not None and head < start):
            return []
    mark = re.match(r"\s*(#+)", first[start][1]) if labelled else None
    depth, ended = len(mark[1]) if mark else 1, False
    out, size, closing, width = [], 0, False, max((len(l) for _, l in lines[start:start + 6]), default=0)
    for n, (page, l) in enumerate(lines[start:]):
        if n and (h := re.match(r"(#+)\s+(.*)", l)):  # a Markdown or Word heading ends the abstract, unless it is a part of it
            if len(h[1]) <= depth or not re.match(rf"(?:{_LABEL}|methods?|results?|conclusions?|findings|setting|design|participants)\b", h[2], re.I):
                ended = True
                break
            l = h[2]
        if size > 150 and _ABS_END.match(l) or size > 5000:
            break
        if not labelled and size > 150 and re.match(r"^introduction\b", l, re.I):
            break
        if l:
            out.append((page, l))
            size += len(l)
        closing = closing or bool(re.match(r"^(?:conclusions?|interpretation|significance)\b", l, re.I))
        if l.endswith(".") and (unmarked and size > 400 and len(l) < .85 * width or closing and not labelled and len(l) < .95 * width):
            break
    return out if (size > 150 or labelled and ended and size > 20) and size <= 5000 else []


def sections(doc: dict) -> dict:
    """Split into named sections: {name: [(page, line)]}."""
    out, current = {"front": []}, "front"
    page1 = doc["pages"][0]["text"].split("\n") if doc["pages"] else []
    opening = max((i for i, l in enumerate(page1) if (m := _HEAD.match(l)) and (m["abstract"] or m["introduction"])), default=0)
    for pg in doc["pages"]:
        for n, line in enumerate(pg["text"].split("\n")):
            m = _HEAD.match(line) if len(line) < 400 else None
            if m:
                name, rest = next(k for k in SECTIONS if m[k]), m["rest"].strip()
                if current == "front" and pg is doc["pages"][0] and name not in ("abstract", "introduction") and n < opening:
                    out[current].append((pg["page"], line))  # a journal called "Materials", or a part of an abstract without its own heading
                    continue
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
        line = re.sub(r"^(?:original |review )?(?:research |clinical )?article\s+(?=[A-Z])", "", " ".join(w["text"] for w in words if abs(w["size"] - size) < .3), flags=re.I)
        if 3 <= len(line.split()) <= 40 and len(line) > 15:
            others = [w["size"] for w in words if w["size"] < size - .3]
            return line if others else None
    return None


def _title(doc: dict, secs: dict, path=None) -> str | None:
    front = [l.strip() for _, l in secs["front"] if l.strip()]
    skip = re.compile(r"^(?:arxiv|doi|https?:|vol|issn|journal|received|accepted|©|copyright|original (?:article|research)|research article|\d+$)|@", re.I)
    lines = [l.lstrip("# ") for l in front[:15] if not skip.search(l) and len(l) > 8]
    meta = (doc["metadata"].get("Title") or "").strip()
    if len(meta) > 15 and not re.search(r"\.(docx?|pdf|tex|indd|qxd|dvi)$|^untitled|^microsoft word|\d+\.\.\d+$|^\S+$", meta, re.I):
        return re.sub(r"\s+", " ", meta).strip("\ufeff ")
    if doc["type"] == "pdf" and path and (big := _largest_text(path)):
        return big[:300]
    if not lines:
        return None
    title = lines[0]
    if len(lines) > 1 and (title.endswith((":", "-", " of", " for", " in", " and", " the", " a", " on", " with")) or lines[1][:1].islower()):
        title += " " + lines[1]
    return title[:300]


def _own_doi(doc: dict, secs: dict) -> list[str]:
    """DOIs on the first two pages or in the file's properties; the one that running heads repeat comes first."""
    tidy = lambda t: re.sub(r"(doi\.org/|10\.\d{4,9}/)\s+", r"\1", re.sub(r"\s*\n\s*(?=doi\.org)", "", t))
    find = lambda t: [d.rstrip(".,;:)]}") for d in _DOI.findall(tidy(t))]
    near = [d for d in find(" ".join(str(v) for v in doc["metadata"].values() if isinstance(v, str))) + [d for pg in doc["pages"][:2] for d in find(pg["text"])] if re.search(r"\d", d.split("/", 1)[1])]
    body = " ".join(find("\n".join(l for k, v in secs.items() if k != "references" for _, l in v))).lower()
    return sorted(dict.fromkeys(near), key=lambda d: -body.split().count(d.lower()))


def analyse(path, ocr: str = "auto", lang: str = "eng") -> dict:
    """Draft a structured record of one paper."""
    doc = load(path, ocr=ocr, lang=lang)
    if not any(pg["text"].strip() for pg in doc["pages"]):
        raise PhdriError("no_text", f"No text could be read from '{doc['file']}'.", "If it is a scan, install Tesseract and try ocr=always.")
    secs = sections(doc)
    body = [k for k in secs if k != "references"]
    whole = " ".join(_text(secs[k]) for k in body)
    if lines := _abstract(doc):
        secs = {"front": secs["front"], "abstract": lines, **{k: v for k, v in secs.items() if k not in ("front", "abstract")}}
    abstract = re.sub(r"(?<=[a-z])-\s(?=[a-z])", "-", _text(secs.get("abstract", []))) or None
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
            for m in _SAMPLE.finditer(line):
                value, unit = int(m[1].replace(",", "")), re.sub(r"\s+", " ", m[2])
                year = 1900 <= value <= 2100 and "," not in m[1] and re.search(r"\b(?:in|since|of|from|until|during|by|and|to|before|after)\s*$|^\s*$", line[:m.start()], re.I)
                if value > 1 and not year and not _NOT_COUNT.search(line[:m.start()]) and not any(v == value and (u is None or u in unit) for v, u in seen):
                    seen.add((value, unit))
                    sizes.append({"n": value, "unit": unit, "page": page, "section": k})
    dois = _own_doi(doc, secs)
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
