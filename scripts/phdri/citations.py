"""References: parsing, DOI verification, formatting in six styles, and text-to-list consistency.

Missing details are reported, never filled in.
"""
from __future__ import annotations

import datetime as dt
import re
import unicodedata

from .common import PhdriError, check_path, clean, norm_text, read_json, similarity, validate

FIELDS = ("id", "type", "title", "authors", "year", "container", "volume", "issue", "pages", "publisher", "place", "doi", "url", "accessed", "edition", "editors", "institution", "isbn")
STYLES = ("apa", "ieee", "harvard", "mla", "chicago", "vancouver")
NUMERIC = ("ieee", "vancouver")
NEEDED = {
    "article": ("authors", "year", "title", "container", "volume", "pages"), "book": ("authors", "year", "title", "publisher"),
    "chapter": ("authors", "year", "title", "container", "editors", "pages", "publisher"), "conference": ("authors", "year", "title", "container"),
    "thesis": ("authors", "year", "title", "institution"), "webpage": ("title", "url", "accessed"),
}


# ---------- DOI ----------

def normalise_doi(value) -> str | None:
    """Return a lower-case bare DOI, or None when the text does not hold one. DOIs are case-insensitive."""
    if not value:
        return None
    from urllib.parse import unquote

    s = str(value).strip()
    if "%2f" in s.lower():
        s = unquote(s)
    s = re.sub(r"(\(\d{4}\)\d+)\s*\[\s*(?=\w)", r"\1[", s)  # older DOIs such as 10.1659/0276-4741(2007)27[32:TLBCFP]2.0.CO;2, which exports write with spaces
    m = re.search(r"10\.\d{4,9}(?:\.\d+)*/[^\s\"<>{}|\\^]+", s)
    if not m:
        return None
    d = m[0].rstrip(".,;:'\"")
    while d and d[-1] in ")]" and d.count({")": "(", "]": "["}[d[-1]]) < d.count(d[-1]):
        d = d[:-1].rstrip(".,;:")
    return d.lower()


def _year_int(v) -> int | None:
    m = re.match(r"\s*(\d{4})", str(v or ""))
    return int(m[1]) if m else None


def _family_key(name: str) -> str:
    return norm_text(name).split(" ")[-1] if norm_text(name) else ""


def compare_metadata(found: dict, title=None, year=None, author=None, container=None) -> dict:
    """Field-by-field comparison of a reference with a registry record."""
    out = {}
    if title:
        s = similarity(title, found.get("title") or "")
        a, b = norm_text(title), norm_text(found.get("title") or "")
        part = len(a) > 20 and len(b) > 20 and (a.startswith(b) or b.startswith(a))  # a missing subtitle
        out["title"] = {"given": title, "found": found.get("title"), "similarity": s, "ok": s >= .85 or part}
    if _year_int(year):
        f = _year_int(found.get("year"))
        out["year"] = {"given": year, "found": f, "ok": f is None or abs(f - _year_int(year)) <= 1}
        if f and f != _year_int(year):
            out["year"]["note"] = "One year apart is common between online and print dates. Use the year of the version cited."
    if author:
        people = found.get("authors") or []
        fam = people[0]["family"] if people else None
        given = author["family"] if isinstance(author, dict) else str(author).split(",")[0]
        whole = norm_text(f"{people[0].get('given', '')} {fam}") if people else ""
        ok = fam is None or _family_key(given) in whole.split() or norm_text(given) == norm_text(fam)
        out["first_author"] = {"given": given, "found": fam, "ok": ok}
    if container and found.get("container"):
        a, b = norm_text(container).replace("&", "and"), norm_text(found["container"])
        short = lambda x, y: len(x.split()) > 1 and len(x.split()) <= len(y.split()) and all(any(w.startswith(v) for w in y.split()) for v in x.split())  # J Exp Psychol
        same = similarity(a, b) >= .85 or short(a, b)
        out["container"] = {"given": container, "found": found["container"], "ok": True if same else None}
        if not same:
            out["container"]["note"] = "The journal or book differs from the registry. It may be an unusual abbreviation, a former title, or the wrong journal. Look."
    return out


def verify_doi(doi, title=None, year=None, author=None, container=None) -> dict:
    """Look a DOI up and compare it. A failed lookup is 'unverified', never 'not_found'."""
    d = normalise_doi(doi)
    if not d:
        return {"doi": str(doi) if doi else None, "status": "unverified", "reason": "This is not a valid DOI pattern.", "checked": False}
    _path()
    from integrations.doi import resolve

    try:
        rec = resolve(d)
    except PhdriError as exc:
        if exc.code == "not_found":
            return {"doi": d, "status": "not_found", "reason": exc.message, "checked": True}
        return {"doi": d, "status": "unverified", "reason": exc.message, "hint": exc.hint, "checked": False}
    cmp = compare_metadata(rec, title, year, author, container)
    bad = [k for k, v in cmp.items() if v["ok"] is False]
    if bad:
        status, reason = "mismatch", "The DOI belongs to a record whose " + ", ".join(b.replace("_", " ") for b in bad) + " differ(s) from the reference."
    elif rec.get("retracted"):
        status, reason = "retracted", "The registry marks this work as retracted or withdrawn."
    elif not title:
        status, reason = "resolved", "The DOI exists, but no title was given to compare with it."
    else:
        status, reason = "verified", "The DOI exists and the supplied details agree."
    return {"doi": d, "status": status, "reason": reason, "checked": True, "retracted": rec.get("retracted"), "notices": rec.get("notices"), "comparison": cmp,
            "record": {k: rec.get(k) for k in ("title", "authors", "year", "container", "volume", "issue", "pages", "publisher", "type")}, "agency": rec.get("agency"),
            "note": "No retraction flag does not prove that a work stands; check the publisher's page or Retraction Watch. Verification does not show that the source supports the sentence citing it."}


_ARXIV = re.compile(r"arxiv(?:\.org/(?:abs|pdf)/|\s*:\s*|\s+)((?:\d{4}\.\d{4,5})|(?:[a-z-]+(?:\.[A-Z]{2})?/\d{7}))(?:v\d+)?", re.I)


def arxiv_doi(ref: dict) -> str | None:
    """The DOI that arXiv gives to every paper, from an arXiv number in the address, journal or number of a reference."""
    m = next((m for k in ("url", "container", "volume", "issue", "pages", "publisher") if (m := _ARXIV.search(str(ref.get(k) or "")))), None)
    return f"10.48550/arxiv.{m[1].lower()}" if m else None


def verify_references(refs: list[dict]) -> dict:
    items, stop = [], None
    for i, r in enumerate(refs):
        label = r.get("id") or r.get("title") or f"reference {i + 1}"
        arx = None if r.get("doi") else arxiv_doi(r)
        if arx:
            r = {**r, "doi": arx, "container": None}
        if not r.get("doi"):
            hint = {"book": "Check a library catalogue or the ISBN.", "chapter": "Check a library catalogue or the ISBN.", "thesis": "Check the university repository.", "webpage": "Open the page and record the access date."}
            items.append({"id": label, "status": "unverified", "checked": False, "reason": "No DOI. This is normal for many books, theses, archives and older works.", "hint": hint.get(r["type"], "Search the title in Crossref or a library catalogue.")})
            continue
        if stop:
            items.append({"id": label, "doi": r["doi"], "status": "unverified", "checked": False, "reason": stop})
            continue
        res = verify_doi(r["doi"], r.get("title"), r.get("year"), (r.get("authors") or [None])[0], r.get("container"))
        items.append({"id": label, **res, **({"looked_up_by": "arXiv number. If a journal has published the paper since, cite that version."} if arx else {})})
        if not res["checked"] and "PHDRI_OFFLINE" in res["reason"]:
            stop = res["reason"]
    count = {}
    for x in items:
        count[x["status"]] = count.get(x["status"], 0) + 1
    look = [{"id": x["id"], "why": k, **v} for x in items for k, v in {"notice": {"notices": x["notices"]} if x.get("notices") else None, "journal": (x.get("comparison") or {}).get("container")}.items() if v and v.get("ok") is not True]
    return clean({"summary": count, "items": items, "to_look_at": look, "all_verified": bool(items) and set(count) == {"verified"}})


def _path():
    import sys

    from . import ROOT

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))


# ---------- reading reference files ----------

_ACCENT = {"'": "\u0301", "`": "\u0300", "^": "\u0302", '"': "\u0308", "~": "\u0303", "=": "\u0304", ".": "\u0307", "c": "\u0327", "v": "\u030c", "u": "\u0306", "H": "\u030b", "k": "\u0328", "r": "\u030a", "d": "\u0323"}
_SPECIAL = {"ss": "ß", "o": "ø", "O": "Ø", "l": "ł", "L": "Ł", "ae": "æ", "AE": "Æ", "oe": "œ", "OE": "Œ", "aa": "å", "AA": "Å", "i": "ı", "j": "ȷ"}


def delatex(s: str) -> str:
    def accent(m):
        letter = m[2].replace("\\i", "i").replace("\\j", "j")
        return unicodedata.normalize("NFC", letter[0] + _ACCENT[m[1]] + letter[1:])

    s = re.sub(r"\\(['`^\"~=.])\s*\{?(\\[ij]|[A-Za-z])\}?", accent, s)
    s = re.sub(r"\\([cvuHkrd])(?:\s*\{(\\[ij]|[A-Za-z])\}|\s+([A-Za-z]))", lambda m: accent([None, m[1], m[2] or m[3]]), s)
    s = re.sub(r"\\(ss|ae|AE|oe|OE|aa|AA|[oOlLij])(?![A-Za-z])\s*(?:\{\})?", lambda m: _SPECIAL[m[1]], s)
    s = re.sub(r"\\(?:emph|textit|textbf|textsc|textrm|text|mathrm)\s*", "", s)
    s = re.sub(r"\\([&%$#_{}])", r"\1", s).replace("---", "—").replace("--", "–").replace("``", "“").replace("''", "”")
    s = re.sub(r"(?<!\\)~", " ", s)
    return re.sub(r"\s+", " ", re.sub(r"(?<!\\)[{}]", "", s)).strip()


def _split_and(s: str) -> list[str]:
    """Split on ' and ' outside braces."""
    out, depth, start = [], 0, 0
    for m in re.finditer(r"[{}]|\s+and\s+", s, re.I):
        if m[0] == "{":
            depth += 1
        elif m[0] == "}":
            depth -= 1
        elif depth == 0:
            out.append(s[start:m.start()])
            start = m.end()
    return [x.strip() for x in out + [s[start:]] if x.strip()]


def parse_name(raw: str) -> dict:
    raw = raw.strip()
    if re.fullmatch(r"\{.*\}", raw, re.S) and "," not in raw:  # {World Health Organization}
        return {"family": delatex(raw), "given": ""}
    parts = [delatex(p) for p in raw.split(",")]
    if len(parts) == 2:
        return {"family": parts[0], "given": parts[1]}
    if len(parts) > 2:
        return {"family": parts[0], "given": f"{parts[2]}, {parts[1]}"}
    words = delatex(raw).split()
    if len(words) == 1:
        return {"family": words[0], "given": ""}
    first = next((i for i, w in enumerate(words[1:-1], 1) if w[0].islower()), len(words) - 1)
    return {"family": " ".join(words[first:]), "given": " ".join(words[:first])}


def parse_bibtex(text: str) -> tuple[list[dict], list[str]]:
    """A small BibTeX reader: nested braces, quoted values, # joins and @string."""
    strings = {m: m for m in "jan feb mar apr may jun jul aug sep oct nov dec".split()}
    refs, warnings, i, n = [], [], 0, len(text)

    def value(i):
        bits = []
        while True:
            while i < n and text[i].isspace():
                i += 1
            if i >= n:
                raise ValueError("unexpected end")
            if text[i] in '{"':
                quote, depth, j = text[i] == '"', 0, i + 1
                while j < n:
                    c = text[j]
                    if c == "\\":
                        j += 2
                        continue
                    if c == "{":
                        depth += 1
                    elif c == "}" and depth:
                        depth -= 1
                    elif depth == 0 and c == ('"' if quote else "}"):
                        break
                    j += 1
                if j >= n:
                    raise ValueError("unclosed value")
                bits.append(text[i + 1:j])
                i = j + 1
            else:
                m = re.compile(r"[^\s,#{}()\"]+").match(text, i)
                if not m:
                    raise ValueError("missing value")
                bits.append(strings.get(m[0].lower(), m[0]))
                i = m.end()
            while i < n and text[i].isspace():
                i += 1
            if i < n and text[i] == "#":
                i += 1
                continue
            return "".join(bits), i

    head = re.compile(r"@\s*([A-Za-z]+)\s*[{(]")
    while m := head.search(text, i):
        kind, i = m[1].lower(), m.end()
        if kind in ("comment", "preamble"):
            continue
        key = None
        try:
            if kind != "string":
                k = re.compile(r"\s*([^,\s}]*)\s*(,|(?=[})]))").match(text, i)
                if not k:
                    raise ValueError("missing key")
                key, i = k[1], k.end()
            fields = {}
            while True:
                f = re.compile(r"[\s,]*([A-Za-z][\w:+-]*)\s*=\s*").match(text, i)
                if not f:
                    break
                fields[f[1].lower()], i = value(f.end())
            if kind == "string":
                strings |= {k: v for k, v in fields.items()}
            else:
                refs.append(_from_bib(kind, key, fields))
        except ValueError as exc:
            warnings.append(f"Entry '{key or kind}' could not be read ({exc}) and was skipped.")
    return refs, warnings


_BIB = {"article": "article", "book": "book", "inbook": "chapter", "incollection": "chapter", "inproceedings": "conference", "conference": "conference",
        "phdthesis": "thesis", "mastersthesis": "thesis", "thesis": "thesis", "online": "webpage", "electronic": "webpage", "www": "webpage", "techreport": "book", "report": "book"}


def _from_bib(kind: str, key: str, f: dict) -> dict:
    t = _BIB.get(kind, "webpage" if f.get("url") and not f.get("journal") else "article")
    g = lambda *ks: next((delatex(f[k]) for k in ks if f.get(k, "").strip()), None)
    y = _year_text(g("year", "date"))
    arx = f.get("eprint") if "arxiv" in (f.get("archiveprefix", "") + f.get("eprinttype", "")).lower() else None
    return record(id=key, type=t, title=g("title"), authors=[parse_name(a) for a in _split_and(f.get("author", "")) if a.lower() != "others"],
                  editors=[parse_name(a) for a in _split_and(f.get("editor", "")) if a.lower() != "others"], year=y, container=g("journal", "journaltitle", "booktitle", "howpublished" if t == "webpage" else "booktitle"),
                  volume=g("volume"), issue=g("number", "issue"), pages=g("pages"), publisher=g("publisher"), place=g("address", "location"), doi=normalise_doi(f.get("doi")),
                  url=(f.get("url") or "").strip().replace("\\_", "_").replace("\\%", "%") or (f"https://arxiv.org/abs/{arx}" if arx else None), accessed=g("urldate"), edition=g("edition"),
                  institution=g("school", "institution"), isbn=g("isbn"))


def _year_text(v) -> str | int | None:
    m = re.search(r"\b(\d{4})([a-z])?\b", str(v or ""))
    return (m[1] + m[2] if m[2] else int(m[1])) if m else None


_CSL = {"article-journal": "article", "article-magazine": "article", "article": "article", "journal-article": "article", "book": "book", "monograph": "book", "report": "book", "chapter": "chapter",
        "book-chapter": "chapter", "paper-conference": "conference", "proceedings-article": "conference", "thesis": "thesis", "dissertation": "thesis", "webpage": "webpage", "dataset": "webpage", "post-weblog": "webpage"}


def from_csl(m: dict) -> dict:
    one = lambda v: (v[0] if v else None) if isinstance(v, list) else v
    people = lambda xs: [{"family": " ".join(filter(None, [p.get("non-dropping-particle"), p.get("family")])) or p.get("literal") or p.get("name") or "", "given": p.get("given") or ""} for p in xs or []]

    def date(k):
        parts = ((m.get(k) or {}).get("date-parts") or [[]])[0] if isinstance(m.get(k), dict) else []
        return [int(x) for x in parts if x]

    issued, seen, t = date("issued"), date("accessed"), _CSL.get(m.get("type"), "article")
    text = lambda v: None if v in (None, "") else re.sub(r"\s+", " ", re.sub(r"</?[a-zA-Z][^>]*>", "", str(one(v)))).strip() or None
    pub = text(m.get("publisher"))
    return record(id=text(m.get("id") or m.get("DOI")), type=t, title=text(m.get("title")), authors=[p for p in people(m.get("author")) if p["family"]], editors=[p for p in people(m.get("editor")) if p["family"]],
                  year=issued[0] if issued else _year_text((m.get("issued") or {}).get("raw") or (m.get("issued") or {}).get("literal")) if isinstance(m.get("issued"), dict) else _year_text(m.get("issued")),
                  container=text(m.get("container-title")), volume=text(m.get("volume")), issue=text(m.get("issue")), pages=text(m.get("page")), publisher=pub, place=text(m.get("publisher-place")),
                  doi=normalise_doi(m.get("DOI")), url=text(m.get("URL")), accessed="-".join(f"{x:02d}" for x in seen) if seen else None, edition=text(m.get("edition")),
                  institution=pub if t == "thesis" else None, isbn=text(m.get("ISBN")))


def record(**kw) -> dict:
    base = {k: None for k in FIELDS} | {"authors": [], "editors": []}
    r = base | {k: v for k, v in kw.items() if k in FIELDS and v not in (None, "")}
    for k in ("volume", "issue", "pages", "edition", "isbn"):
        if r[k] is not None:
            r[k] = str(r[k])
    if r["pages"]:
        r["pages"] = re.sub(r"\s*[-‐‑–—]+\s*", "–", r["pages"])
    return r


def as_records(items: list[dict]) -> list[dict]:
    """Accept internal or CSL-JSON records and check them against the schema."""
    out = []
    for m in items:
        if not isinstance(m, dict):
            raise PhdriError("invalid_input", "Each reference must be an object.")
        if set(m) <= set(FIELDS) and m.get("type") in NEEDED:
            r = record(**m)
            r["doi"] = normalise_doi(m.get("doi")) or m.get("doi")
        else:
            r = from_csl(m)
        out.append(validate(r, "reference"))
    return out


def load_references(path) -> list[dict]:
    refs, _ = load_references_with_warnings(path)
    return refs


def load_references_with_warnings(path) -> tuple[list[dict], list[str]]:
    p = check_path(path)
    ext, warnings = p.suffix.lower(), []
    if ext == ".bib":
        from .documents import read_text

        refs, warnings = parse_bibtex(read_text(p))
    elif ext == ".json":
        data = read_json(p)
        data = data.get("references") or data.get("items") if isinstance(data, dict) else data
        if not isinstance(data, list):
            raise PhdriError("invalid_input", "The JSON file must hold a list of references.")
        refs = as_records(data)
    else:
        raise PhdriError("unsupported_type", f"'{ext}' reference files are not supported.", "Export .bib or CSL .json from Zotero, EndNote or Mendeley.")
    if not refs:
        raise PhdriError("empty_file", f"No references were found in '{p.name}'." + (" " + warnings[0] if warnings else ""))
    return refs, warnings


# ---------- formatting ----------

def missing_fields(r: dict) -> list[str]:
    need_ = [k for k in NEEDED[r["type"]] if not r.get(k)]
    if r["type"] == "article" and r.get("doi"):  # online-first articles may lack these
        need_ = [k for k in need_ if k not in ("volume", "pages")]
    if r["type"] == "book" and r.get("editors") and "authors" in need_:
        need_.remove("authors")
    if r["type"] == "thesis" and r.get("publisher") and "institution" in need_:
        need_.remove("institution")
    return need_


def _initials(given: str, sep=". ", end=".") -> str:
    """'Mary-Ann J.' -> 'M.-A. J.'"""
    words = [w for w in re.split(r"[\s.]+", given.split(",")[0]) if w]
    one = lambda w: (end.strip() + "-").join(x[0].upper() for x in w.split("-") if x)
    return sep.join(one(w) for w in words) + end if words else ""


def _suffix(p):
    g = p.get("given", "")
    return g.split(",", 1)[1].strip() if "," in g else ""


def _join(xs, last, comma=True):
    if len(xs) < 2:
        return "".join(xs)
    return ", ".join(xs[:-1]) + (", " if comma and len(xs) > 2 else " ") + f"{last} " + xs[-1]


def _apa_names(ps, first_initials=False):
    n = [(f"{_initials(p['given'])} {p['family']}" if first_initials else f"{p['family']}, {_initials(p['given'])}") + (f", {_suffix(p)}" if _suffix(p) else "") if p.get("given") else p["family"] for p in ps]
    if len(n) > 20:
        return ", ".join(n[:19]) + ", \u2026 " + n[-1]
    return _join(n, "&") if first_initials else (n[0] if len(n) == 1 else ", ".join(n[:-1]) + ", & " + n[-1])


def _ieee_names(ps):
    n = [f"{_initials(p['given'])} {p['family']}" + (f" {_suffix(p)}" if _suffix(p) else "") if p.get("given") else p["family"] for p in ps]
    return f"{n[0]} et al." if len(n) > 6 else _join(n, "and")


def _harv_names(ps):
    n = [f"{p['family']}, {_initials(p['given'], '.')}" if p.get("given") else p["family"] for p in ps]
    return f"{n[0]} *et al.*" if len(n) > 3 else _join(n, "and", comma=False)


def _full(p, flip):
    g, s = p.get("given", "").split(",")[0].strip(), _suffix(p)
    if not g:
        return p["family"]
    return (f"{p['family']}, {g}" if flip else f"{g} {p['family']}") + (f", {s}" if s else "")


def _mla_names(ps):
    if len(ps) > 2:
        return _full(ps[0], True) + ", et al."
    return _full(ps[0], True) + (f", and {_full(ps[1], False)}" if len(ps) == 2 else "")


def _chi_names(ps):
    n = [_full(p, i == 0) for i, p in enumerate(ps)]
    return ", ".join(n[:7]) + ", et al." if len(n) > 10 else (n[0] if len(n) == 1 else ", ".join(n[:-1]) + ", and " + n[-1])


def _van_names(ps):
    n = [f"{p['family']} {_initials(p['given'], '', '').replace('-', '')}".strip() if p.get("given") else p["family"] for p in ps]
    return ", ".join(n[:6]) + (", et al" if len(n) > 6 else "")


def _ord(e):
    e = re.sub(r"\s*(?:edition|edn?\.?)\s*$", "", str(e), flags=re.I).strip()
    if e.isdigit():
        i = int(e)
        return f"{i}{'th' if 10 <= i % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(i % 10, 'th')}"
    return e


def _dot(s):
    return s if not s or re.search(r"[.?!][”\"*]*$", s) else s + "."


def _day(iso, style):
    try:
        d = dt.date.fromisoformat(str(iso)[:10])
    except ValueError:
        return str(iso)
    if style == "harvard":
        return f"{d.day} {d:%B %Y}"
    if style == "mla":
        return f"{d.day} {d:%B} {d.year}" if d.month in (5, 6, 7) else f"{d.day} {'Sept' if d.month == 9 else d.strftime('%b')}. {d.year}"
    if style == "vancouver":
        return f"{d.year} {d:%b} {d.day}"
    if style == "ieee":
        return f"{'Sept.' if d.month == 9 else d.strftime('%B') if d.month in (5, 6, 7) else d.strftime('%b') + '.'} {d.day}, {d.year}"
    return f"{d:%B} {d.day}, {d.year}"


def _full_pages(p, short=False):
    """Vancouver shortens 123–128 to 123-8."""
    m = re.fullmatch(r"(\d+)–(\d+)", p or "")
    if not short or not m or len(m[1]) != len(m[2]):
        return (p or "").replace("–", "-") if short else p
    a, b = m[1], m[2]
    i = next((k for k in range(len(a)) if a[k] != b[k]), len(a) - 1)
    return f"{a}-{b[i:]}"


def _pp(p, single="p. ", many="pp. "):
    return (many if re.search(r"[–,]", p) else single) + p


def format_reference(ref: dict, style: str = "apa") -> dict:
    """Format one reference. Italics are marked with asterisks. Title capitals are left as given."""
    if style not in STYLES:
        raise PhdriError("invalid_input", f"Unknown style '{style}'.", "Use " + ", ".join(STYLES) + ".")
    r = as_records([ref])[0]
    t, miss = r["type"], missing_fields(r)
    title, year = r["title"] or "[title missing]", str(r["year"]) if r["year"] else None
    au, ed = r["authors"], r["editors"]
    doi = f"https://doi.org/{r['doi']}" if r["doi"] else None
    link, pages, vol, iss, con, pub, place = doi or r["url"], r["pages"], r["volume"], r["issue"], r["container"], r["publisher"], r["place"]
    inst = r["institution"] or (pub if t == "thesis" else None)
    as_ed = not au and ed and t == "book"
    lead = au or (ed if as_ed else [])
    edition = _ord(r["edition"]) if r["edition"] else None
    out = globals()[f"_{style}"](**locals())
    out = re.sub(r"\s+([,.;:])(?=\s|$)", r"\1", re.sub(r" {2,}", " ", out)).replace("..,", ".,").strip()
    out = re.sub(r"(?<!\.)\.\.(?!\.)(?=\s|$)", ".", out)
    if len(lead) > 20:
        out = out.replace(", \u2026 ", ", . . . ", 1)  # spaced ellipsis, restored after punctuation is tidied
    warn = [f"Missing {m}: add it from the source." for m in miss]
    if style in ("apa", "vancouver", "harvard", "ieee"):
        warn.append("Check title capitals: this style uses sentence case for article titles.") if _looks_title_case(title) else None
    if style in ("mla", "chicago") and not _looks_title_case(title) and len(title.split()) > 3:
        warn.append("Check title capitals: this style uses headline case for English titles.")
    return {"id": r["id"], "style": style, "text": out, "missing": miss, "warnings": warn, "complete": not miss}


def _looks_title_case(t):
    words = [w for w in re.findall(r"[A-Za-z][\w'-]*", t)[1:] if len(w) > 3 and not w.isupper()]
    return len(words) >= 3 and sum(w[0].isupper() for w in words) / len(words) > .7


def _apa(r, t, title, year, au, ed, link, pages, vol, iss, con, pub, inst, lead, as_ed, edition, **_):
    who = _dot(_apa_names(lead)) + (f" ({'Eds.' if len(ed) > 1 else 'Ed.'})." if as_ed else "") if lead else ""
    y = f"({year or 'n.d.'})."
    e = f" ({edition} ed.)" if edition else ""
    if t == "article":
        body = _dot(title) + (f" *{con}*" if con else "") + (f", *{vol}*" if vol else "") + (f"({iss})" if iss and vol else f", ({iss})" if iss else "") + (f", {pages}" if pages else "") + "."
    elif t == "book":
        body = f"*{title}*{e}." + (f" {_dot(pub)}" if pub else "")
    elif t in ("chapter", "conference") and (t == "chapter" or ed or pages):
        inner = "; ".join([f"{edition} ed."] * bool(edition)) + (", " if edition and pages else "") + (_pp(pages) if pages else "")
        body = _dot(title) + " In " + (f"{_apa_names(ed, True)} ({'Eds.' if len(ed) > 1 else 'Ed.'}), " if ed else "") + f"*{con or '[book title missing]'}*" + (f" ({inner})" if inner else "") + "." + (f" {_dot(pub)}" if pub else "")
    elif t == "conference":
        body = f"*{title}*" + " [Paper presentation]." + (f" {_dot(con)}" if con else "")
    elif t == "thesis":
        body = f"*{title}* [Doctoral dissertation" + (f", {inst}" if inst else "") + "]."
    else:
        body = f"*{title}*." + (f" {_dot(con)}" if con and con != " ".join(a["family"] for a in au) else "")
    parts = [who, y, body] if who else [re.sub(r"\.$", "", _dot(title)) + "." if t not in ("book", "thesis", "webpage") else f"*{title}*{e if t == 'book' else ''}.", y,
                                         body.split(_dot(title), 1)[-1].strip() if t not in ("book", "thesis", "webpage") else re.sub(r"^\*.*?\*(?: \([^)]*ed\.\))?\.?\s*", "", body)]
    return " ".join(p for p in parts if p) + (f" {link}" if link else "")


def _ieee(r, t, title, year, au, ed, doi, link, pages, vol, iss, con, pub, place, inst, lead, as_ed, edition, **_):
    who = _ieee_names(lead) + (", Eds.," if as_ed and len(ed) > 1 else ", Ed.," if as_ed else ",") if lead else ""
    pp = _pp(pages) if pages else None
    tail = f", doi: {r['doi']}." if doi else "."
    house = (f"{place}: " if place else "") + pub if pub else None
    if t == "article":
        s = f"“{title},” " + ", ".join(filter(None, [f"*{con}*" if con else None, f"vol. {vol}" if vol else None, f"no. {iss}" if iss else None, pp, year])) + tail
    elif t == "book":
        s = f"*{title}*" + (f", {edition} ed." if edition else ".") + " " + ", ".join(filter(None, [house, year])) + tail
    elif t in ("chapter", "conference"):
        eds = _ieee_names(ed) + (", Eds." if len(ed) > 1 else ", Ed.") if ed else None
        s = f"“{title},” in " + ", ".join(filter(None, [f"*{con}*" if con else None, f"{edition} ed." if edition else None, eds, house, year, pp])) + tail
    elif t == "thesis":
        s = f"“{title},” Ph.D. dissertation, " + ", ".join(filter(None, [inst, place, year])) + tail
    else:
        s = f"“{title}.” " + (_dot(con) + " " if con else "") + (f"Accessed: {_day(r['accessed'], 'ieee')}. " if r["accessed"] else "")
    if link and not doi:
        s = s.rstrip() + f" [Online]. Available: {link}"
    return f"{who} {s}".strip()


def _harvard(r, t, title, year, au, ed, doi, link, pages, vol, iss, con, pub, place, inst, lead, as_ed, edition, **_):
    who = _harv_names(lead) + (" (eds)" if as_ed and len(ed) > 1 else " (ed.)" if as_ed else "") if lead else ""
    y = f"({year or 'no date'})"
    at = f" Available at: {link}" + (f" (Accessed: {_day(r['accessed'], 'harvard')})." if r["accessed"] and not doi else "." if not doi else "") if link else ""
    house = ((f"{place}: " if place else "") + pub if pub else "")
    e = f" {edition} edn." if edition else ""
    pp = f", {_pp(pages)}" if pages else ""
    if t == "article":
        b = f"‘{title}’, *{con or '[journal missing]'}*" + (f", {vol}" if vol else "") + (f"({iss})" if iss else "") + pp + "."
    elif t == "book":
        b = f"*{title}*.{e}" + (f" {_dot(house)}" if house else "")
    elif t in ("chapter", "conference"):
        eds = _harv_names(ed) + (" (eds) " if len(ed) > 1 else " (ed.) ") if ed else ""
        b = f"‘{title}’, in {eds}*{con or '[book title missing]'}*.{e}" + (f" {house}" if house else "") + (pp if house else f" {_pp(pages)}" if pages else "") + "."
    elif t == "thesis":
        b = f"*{title}*. PhD thesis." + (f" {_dot(inst)}" if inst else "")
    else:
        b = f"*{title}*" + (f", *{con}*" if con else "") + "."
    b = b.replace("..", ".")
    return (f"{who} {y} {b}" if who else re.sub(r"^([‘*].*?[’*])", lambda m: f"{m[1]} {y}", b, count=1)) + at


def _mla(r, t, title, year, au, ed, link, pages, vol, iss, con, pub, inst, lead, as_ed, edition, **_):
    who = _mla_names(lead) + (", editors" if as_ed and len(ed) > 1 else ", editor" if as_ed else "") if lead else ""
    pp = _pp(pages) if pages else None
    if t in ("book", "thesis"):
        head = f"*{_dot(title)}*"
        bits = [f"{edition} ed." if edition else None, pub, year] if t == "book" else [year, inst, "PhD dissertation"]
    else:
        head = f"“{_dot(title)}”"
        eds = "edited by " + (_full(ed[0], False) + (" et al." if len(ed) > 2 else f" and {_full(ed[1], False)}" if len(ed) == 2 else "")) if ed else None
        bits = [f"*{con}*" if con else None, eds, f"{edition} ed." if edition else None, f"vol. {vol}" if vol else None, f"no. {iss}" if iss else None, pub if t != "article" else None, year, pp]
    if t == "webpage" and not link:
        bits.append(None)
    core = ", ".join(b for b in bits if b)
    s = " ".join(filter(None, [_dot(who) if who else "", head, core + (", " if link and core else "") + (link or "") + "."]))
    return s + (f" Accessed {_day(r['accessed'], 'mla')}." if r["accessed"] and not r["doi"] else "")


def _chicago(r, t, title, year, au, ed, link, pages, vol, iss, con, pub, place, inst, lead, as_ed, edition, **_):
    who = _chi_names(lead) + (", eds" if as_ed and len(ed) > 1 else ", ed" if as_ed else "") if lead else ""
    y = f"{year or 'n.d.'}."
    house = ((f"{place}: " if place else "") + pub if pub else "")
    e = f" {edition} ed." if edition else ""
    if t == "article":
        b = f"“{_dot(title)}” " + (f"*{con}*" if con else "") + (f" {vol}" if vol else "") + (f" ({iss})" if iss else "") + (f": {pages}" if pages else "") + "."
    elif t == "book":
        b = f"*{title}*.{e}" + (f" {_dot(house)}" if house else "")
    elif t in ("chapter", "conference"):
        b = f"“{_dot(title)}” In *{con or '[book title missing]'}*" + (f", edited by {_join([_full(p, False) for p in ed], 'and')}" if ed else "") + (f", {pages}" if pages else "") + f".{e}" + (f" {_dot(house)}" if house else "")
    elif t == "thesis":
        b = f"“{_dot(title)}” PhD diss." + (f", {inst}." if inst else "")
    else:
        b = f"“{_dot(title)}”" + (f" {_dot(con)}" if con else "") + (f" Accessed {_day(r['accessed'], 'chicago')}." if r["accessed"] else "")
    return (f"{_dot(who)} {y} {b}" if who else re.sub(r"^([“*].*?[”*]\.?)", lambda m: f"{m[1]} {y}", b, count=1)) + (f" {link}." if link else "")


def _vancouver(r, t, title, year, au, ed, doi, link, pages, vol, iss, con, pub, place, inst, lead, as_ed, edition, **_):
    who = _dot(_van_names(lead) + (", editors" if as_ed and len(ed) > 1 else ", editor" if as_ed else "")) if lead else ""
    house = (f"{place}: " if place else "") + (pub or "")
    imprint = "; ".join(filter(None, [house.strip(), year]))
    pp = _full_pages(pages, True)
    e = f" {edition} ed." if edition else ""
    if t == "article":
        cite = (vol or "") + (f"({iss})" if iss else "") + (f":{pp}" if pp else "")
        b = f"{_dot(title)} {_dot(con or '[journal missing]')} {year or '[date unknown]'}" + (f";{cite}" if cite else "") + "."
    elif t == "book":
        b = f"{_dot(title)}{e} {_dot(imprint)}"
    elif t in ("chapter", "conference"):
        b = f"{_dot(title)} In: " + (f"{_van_names(ed)}, editor{'s' if len(ed) > 1 else ''}. " if ed else "") + f"{_dot(con or '[book title missing]')}{e} {_dot(imprint)}" + (f" p. {pp}." if pp else "")
    elif t == "thesis":
        b = f"{title} [dissertation]. " + _dot((f"{place}: " if place else "") + "; ".join(filter(None, [inst, year])))
    else:
        b = f"{title} [Internet]. " + (f"{_dot(con)} " if con else "") + (year or "[date unknown]") + (f" [cited {_day(r['accessed'], 'vancouver')}]" if r["accessed"] else "") + "."
    tail = f" doi: {r['doi']}" if doi else f" Available from: {link}" if link else ""
    return f"{who} {b}{tail}".strip()


def in_text(ref: dict, style: str = "apa", number: int | None = None, narrative: bool = False) -> str:
    if style not in STYLES:
        raise PhdriError("invalid_input", f"Unknown style '{style}'.", "Use " + ", ".join(STYLES) + ".")
    r = as_records([ref])[0]
    if style in NUMERIC:
        if not number:
            raise PhdriError("invalid_input", "Numbered styles need the reference's number.")
        return f"[{number}]" if style == "ieee" else f"({number})"
    fam = [p["family"] for p in r["authors"] or r["editors"]]
    if not fam:
        t = (r["title"] or "[title missing]").split(":")[0]
        fam = [f"*{t}*" if r["type"] in ("book", "thesis") else f"“{t}”"]
    limit = {"apa": 2, "harvard": 3, "mla": 2, "chicago": 3}[style]
    if len(fam) > limit:
        who = fam[0] + (" *et al.*" if style == "harvard" else " et al.")
    elif len(fam) == 1:
        who = fam[0]
    else:
        amp = "&" if style == "apa" and not narrative else "and"
        who = _join(fam, amp, comma=style == "chicago")
    y = str(r["year"] or {"apa": "n.d.", "harvard": "no date", "chicago": "n.d.", "mla": ""}[style])
    if style == "mla":
        return who if narrative else f"({who})"
    if narrative:
        return f"{who} ({y})"
    return f"({who} {y})" if style == "chicago" else f"({who}, {y})"


def format_bibliography(refs: list[dict], style: str = "apa") -> dict:
    """Numbered styles keep the given order (order of first citation). Others sort by author, year and title,
    and add a, b, c where the same authors have several works in a year."""
    rs = as_records(refs)
    if style not in NUMERIC:
        by = lambda r: ([norm_text(p["family"]) + " " + norm_text(p.get("given", "")) for p in r["authors"] or r["editors"]] or [re.sub(r"^(the|an?) ", "", norm_text(r["title"] or ""))], str(r["year"] or ""), norm_text(r["title"] or ""))
        rs = sorted(rs, key=by)
        if style != "mla":
            groups: dict = {}
            for r in rs:
                fams = [norm_text(p["family"]) for p in r["authors"]]
                if fams and isinstance(r["year"], int):
                    key = (tuple(fams) if len(fams) <= 2 else (fams[0], "etal"), r["year"])
                    groups.setdefault(key, []).append(r)
            for g in groups.values():
                if len(g) > 1 and len({tuple(norm_text(p["family"]) for p in r["authors"]) for r in g}) == 1:
                    for i, r in enumerate(g[:26]):
                        r["year"] = f"{r['year']}{chr(97 + i)}"
    items = [format_reference(r, style) for r in rs]
    lines = []
    for i, x in enumerate(items, 1):
        x["in_text"] = in_text(rs[i - 1], style, number=i)
        lines.append({"ieee": f"[{i}] ", "vancouver": f"{i}. "}.get(style, "") + x["text"])
    return {"style": style, "text": "\n\n".join(lines), "items": items, "incomplete": [x["id"] or x["text"][:60] for x in items if not x["complete"]],
            "note": "Asterisks mark italics. Compare with the institution's or journal's own variant of the style."}


# ---------- consistency ----------

_CAP = r"[A-ZÀ-ÖØ-ÞĀ-ŽΑ-ΩА-Я]"
_NAME = rf"(?:(?:van|von|de|der|den|del|della|di|da|dos|la|le|al|el|bin|ten|ter)[ -])*(?:[dDlO]['’])?{_CAP}[\w'’‐-]*(?:-{_CAP}[\w'’]*)?"
_WHO = rf"(?P<who>(?:{_NAME})(?:\s+(?:{_CAP}[\w'’-]*))*?(?:(?:,\s*(?:and\s+|&\s*)?|\s+(?:and|&)\s+)(?:{_NAME}))*(?:,?\s+(?:\*?et\s+al\.?\*?|and\s+(?:others|colleagues)))?)"
_YEARS = r"(?P<years>(?:\d{4}|n\.d\.|no date|in press)[a-z]?(?:\s*,\s*(?:(?:\d{4})[a-z]?|[a-z](?=\s*(?:[,;)]|$))))*)"
_NARR = re.compile(rf"{_WHO}(?:['’]s)?\s*\(\s*{_YEARS}(?:\s*[,:]\s*(?:pp?\.|para\.|ch\.|\d)[^)]*)?\)")
_PART = re.compile(rf"(?:^|\b(?:see(?: also)?|cf\.|e\.g\.,?|i\.e\.,?|for example,?|as cited in|cited in|in)\s+){_WHO}\s*,?\s+{_YEARS}")
_NOT_NAMES = {"in", "table", "figure", "fig", "chapter", "section", "equation", "appendix", "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december",
              "since", "from", "between", "during", "until", "version", "windows", "the", "world cup", "olympics", "covid"}


def _find_author_year(text: str) -> list[dict]:
    out, used = [], []

    def add(m, base, raw):
        who = re.sub(r"\*", "", m["who"]).strip(" ,")
        words = who.split()
        while words and words[0].lower().rstrip(".,") in {"in", "the", "as", "by", "and", "but", "while", "although", "however", "since", "from", "see", "both", "also", "later", "following", "according", "unlike", "like", "when", "for", "to", "work"}:
            words.pop(0)
        who = " ".join(words)
        if not who or who.lower() in _NOT_NAMES or words[0].lower() in _NOT_NAMES:
            return
        etal = bool(re.search(r"\bet\s+al|and (?:others|colleagues)", who))
        core = re.sub(r",?\s+(?:et\s+al\.?|and (?:others|colleagues)).*$", "", who)
        names = [x.strip() for x in re.split(r"\s*,\s*(?:and\s+|&\s*)?|\s+(?:and|&)\s+", core) if x.strip()]
        prev = None
        for y in re.split(r"\s*,\s*", m["years"]):
            if re.fullmatch(r"[a-z]", y) and prev:
                y = prev[:4] + y
            prev = y
            out.append({"names": names, "et_al": etal, "year": y, "text": raw.strip(), "position": base})

    for g in re.finditer(r"[(\[]([^()\[\]]{4,600})[)\]]", text):
        hit = False
        for part in g[1].split(";"):
            m = _PART.search(part.strip())
            if m:
                add(m, g.start(), g[0])
                hit = True
        if hit:
            used.append(g.span())
    for m in _NARR.finditer(text):
        if not any(a <= m.start("years") < b for a, b in used):
            add(m, m.start(), m[0])
    return sorted(out, key=lambda c: c["position"])


def _expand(s: str) -> list[int]:
    nums = []
    for part in re.split(r"\s*[,;]\s*", s):
        m = re.fullmatch(r"\[?(\d{1,3})\]?(?:\s*[-–—]\s*\[?(\d{1,3})\]?)?", part.strip())
        if not m:
            return []
        a, b = int(m[1]), int(m[2] or m[1])
        if b < a or b - a > 200:
            return []
        nums += range(a, b + 1)
    return nums


def _find_numeric(text: str) -> list[dict]:
    text = re.sub(r"\]\s*([-–—,])\s*\[", r"\1", text)
    return [{"numbers": n, "text": m[0], "position": m.start()} for m in re.finditer(r"(?<![\w\]])\[\s*(\d{1,3}(?:\s*[-–—,;]\s*\d{1,3})*)\s*(?:,\s*pp?\.\s*[\d–-]+)?\]|(?<=\w)\[(\d{1,3}(?:\s*[-–—,;]\s*\d{1,3})*)\]", text) if (n := _expand(m[1] or m[2]))]


def _strip_list(text: str) -> tuple[str, bool]:
    ms = list(re.finditer(r"^\s*#*\s*(?:\d+\.?\s*)?(?:references|bibliography|works cited|reference list|literature cited)\s*:?\s*$", text, re.I | re.M))
    if not ms or ms[-1].start() < len(text) * .3:
        return text, False
    end = re.search(r"^\s*#*\s*(?:appendix|appendices|annex)\b.*$", text[ms[-1].end():], re.I | re.M)
    return text[:ms[-1].start()] + (text[ms[-1].end() + end.start():] if end else ""), True


def check_citations(text: str, refs: list[dict]) -> dict:
    """Match in-text citations with the reference list in both directions."""
    rs = as_records(refs)
    body, cut = _strip_list(text)
    # A heading must not run into an author name that starts the next line
    body = re.sub(r"(?mi)^[ \t]*(?:#+ .*|\d+(?:\.\d+)*\.?[ \t]+[A-Z][^.,;()\n]{0,60}|(?:chapter \d+.{0,60}|abstract|introduction|background|literature review|methods?|methodology|results|findings|discussion|conclusions?|limitations))[ \t]*$", ".", body)
    num, ay = _find_numeric(body), _find_author_year(body)
    style = "numeric" if len(num) > len(ay) else "author-date"
    cited, missing, wrong, ambiguous, order = set(), [], [], [], []
    if style == "numeric":
        top = 0
        for c in num:
            for k in c["numbers"]:
                if not 1 <= k <= len(rs):
                    missing.append({"citation": c["text"], "problem": f"no reference number {k}"})
                elif k - 1 not in cited:
                    cited.add(k - 1)
                    if k != top + 1:
                        order.append(k)
                    top = max(top, k)
    else:
        fams = [[norm_text(p["family"]) for p in r["authors"] or r["editors"]] for r in rs]
        years = [str(r["year"] or "n.d.") for r in rs]
        seen = set()
        for c in ay:
            key = (tuple(c["names"]), c["et_al"], c["year"])
            if key in seen:
                continue
            seen.add(key)
            want, y = [norm_text(n) for n in c["names"]], c["year"]

            def names_fit(i):
                f = fams[i]
                if not f:
                    return similarity(" ".join(c["names"]), rs[i]["title"] or "") > .6
                if not (want[0] == f[0] or f[0].endswith(" " + want[0]) or want[0].endswith(" " + f[0])):
                    return False
                return len(f) > 1 if c["et_al"] else len(want) == len(f) and all(a == b or b.endswith(" " + a) for a, b in zip(want, f))

            fit = [i for i in range(len(rs)) if names_fit(i)]
            exact = [i for i in fit if years[i] == y]
            loose = [i for i in fit if years[i][:4] == y[:4] and not (years[i][4:] and y[4:])] if not exact else []
            label = f"{' & '.join(c['names'])}{' et al.' if c['et_al'] else ''}, {y}"
            if len(exact) == 1:
                cited.add(exact[0])
            elif exact or loose:
                hit = exact or loose
                cited.update(hit)
                if len(hit) > 1:
                    ambiguous.append({"citation": label, "matches": [rs[i]["id"] or rs[i]["title"] for i in hit], "fix": "Use a and b after the year, or name more authors."})
            elif fit:
                wrong.append({"citation": label, "problem": "year differs from the list", "list_years": sorted({years[i] for i in fit})})
                cited.update(fit if len(fit) == 1 else [])
            else:
                near = [i for i in range(len(rs)) if fams[i] and similarity(c["names"][0], fams[i][0]) > .8 and years[i][:4] == y[:4]]
                missing.append({"citation": label, "problem": "not in the reference list", **({"similar": [rs[i]["id"] or rs[i]["title"] for i in near]} if near else {})})
                # A misspelt or miscounted citation still points at its reference
                cited.update(near)
    uncited = [r["id"] or r["title"] for i, r in enumerate(rs) if i not in cited]
    found = num if style == "numeric" else ay
    return clean({"citation_style": style, "citations_found": len(found), "references": len(rs), "missing_from_list": missing, "year_mismatches": wrong, "ambiguous": ambiguous,
                  "not_cited": uncited, "out_of_order": order, "mixed_styles": bool(num) and bool(ay) and min(len(num), len(ay)) >= 3, "reference_section_ignored": cut,
                  "consistent": bool(found) and not (missing or wrong or ambiguous or uncited or order),
                  "note": "Citations are found by pattern. Footnote styles, legal and archival citations are not covered; check those by hand." + ("" if found else " No citations were recognised.")})


def find_duplicates(refs: list[dict]) -> list[dict]:
    rs, out = as_records(refs), []
    for i, a in enumerate(rs):
        for b in rs[i + 1:]:
            ids = [a["id"] or a["title"], b["id"] or b["title"]]
            if a["doi"] and a["doi"] == b["doi"]:
                out.append({"references": ids, "reason": "same DOI", "certainty": "certain"})
                continue
            s = similarity(a["title"], b["title"])
            ya, yb = _year_int(a["year"]), _year_int(b["year"])
            nums = lambda r: re.findall(r"\d+|\b(?:i{1,3}|iv|v)\b", norm_text(r["title"] or ""))
            if s > .92 and nums(a) == nums(b) and (not ya or not yb or abs(ya - yb) <= 2) and similarity((a["authors"] or [{"family": "x"}])[0]["family"], (b["authors"] or [{"family": "x"}])[0]["family"]) > .7:
                both = a["doi"] and b["doi"]
                out.append({"references": ids, "reason": "near-identical title, author and year" + (", but different DOIs: may be a preprint and its published version" if both else ""), "certainty": "check", "title_similarity": s})
    return out
