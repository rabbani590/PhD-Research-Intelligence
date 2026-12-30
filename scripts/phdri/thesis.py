"""Consistency checks across thesis chapters. Findings are prompts for the author, not corrections."""
from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

from . import ROOT
from .common import PhdriError, check_path, clean, norm_text, read_yaml, validate
from .documents import load

_CAPTION = re.compile(r"^\s*(?:\*\*)?(Figure|Fig\.|Table)\s+((?:[A-Z]|\d+)(?:[.\-]\d+)*)(?![.\-]?\d)(?:\s*[.:|–—-]\s*\S|\s{2,}\S|\s(?-i:[A-Z]))", re.I)
_REF = re.compile(r"\b(Figures?|Figs?\.?|Tables?)\s+((?:[A-Z]|\d+)(?:[.\-]\d+)*)(?:\s*(?:,|and|&|to|–|-)\s*((?:[A-Z]\.)?\d+(?:[.\-]\d+)*))?")
_CHAPTER = re.compile(r"^\s*#*\s*chapter\s+(\d+|[ivxl]+|one|two|three|four|five|six|seven|eight|nine|ten)\b\s*[:.–—-]?\s*(.*)$", re.I)
_IDS = re.compile(r"\b(RQ|RO|SQ|H|Objective|Hypothesis|Research question|Research objective)\s*-?(\d+[a-z]?)\b", re.I)
_WORDS = {w: i for i, w in enumerate("one two three four five six seven eight nine ten".split(), 1)}
_PLACE = re.compile(r"Error! (?:Reference source not found|Bookmark not defined)|\bTODO\b|\bTBC\b|\bTBD\b|\bXX+\b|\[(?:citation needed|insert[^\]]*|verify|to be supplied[^\]]*|ref(?:erence)?\??|\?+)\]|\?\?+|lorem ipsum|ILLUSTRATIVE", re.I)
_SPELL = [("analyse", "analyze"), ("behaviour", "behavior"), ("organisation", "organization"), ("colour", "color"), ("modelling", "modeling"), ("centre", "center"), ("labelled", "labeled"),
          ("generalise", "generalize"), ("randomised", "randomized"), ("optimise", "optimize"), ("favour", "favor"), ("programme", "program"), ("utilise", "utilize"), ("characterise", "characterize"), ("recognise", "recognize")]
_KNOWN = set("PDF URL HTML USA UK EU UN PhD MSc BSc DOI ISBN II III IV VI VII VIII IX XI XII AM PM OK ID CEO DNA RNA NASA IEEE APA MLA ISO TODO TBC TBD XX RQ RO SQ CI SD SE IQR ANOVA HTTP HTTPS WWW".split())
_KEYS = [("references", r"^(?:references|bibliography|works cited)\b"), ("methods", r"method|research design|materials"), ("results", r"result|finding|analysis|evaluation"),
         ("discussion", r"discussion"), ("conclusion", r"conclusion|concluding"), ("introduction", r"introduction"), ("literature", r"literature|related work|theoretical")]


def _roman(s: str) -> int | None:
    v, total = {"i": 1, "v": 5, "x": 10, "l": 50}, 0
    s = s.lower()
    if any(c not in v for c in s):
        return None
    for a, b in zip(s, s[1:] + " "):
        total += -v[a] if b != " " and v[a] < v[b] else v[a]
    return total


def _role(title: str) -> str | None:
    return next((k for k, rx in _KEYS if re.search(rx, title.strip(), re.I)), None)


def _lines(files) -> list[dict]:
    """Flatten files into lines, each tagged with chapter, part role and location."""
    out, chapter, role = [], None, None
    known = re.compile(r"^(?:\d+\.?\s+)?(abstract|introduction|(?:literature review|related work)|(?:research )?method(?:s|ology)|results?(?: and discussion)?|findings|discussion|conclusions?|references|bibliography|appendi(?:x|ces).*)$", re.I)
    for f in files:
        doc = load(f)
        role = None if len(files) > 1 else role
        for pg in doc["pages"]:
            for i, line in enumerate(pg["text"].split("\n"), 1):
                raw = line.strip()
                m = _CHAPTER.match(raw) if len(raw) < 150 else None
                head = re.match(r"^#{1,2}\s+(.*)", raw)
                is_chapter = bool(m and (head or not re.search(r"[.!?]$", raw)) and not re.search(r"\.{4,}|\s\d+$", raw))
                title = None
                if is_chapter:
                    s = m[1].lower()
                    chapter = int(s) if s.isdigit() else _WORDS.get(s) or _roman(s)
                    title = m[2]
                elif head:
                    title = head[1]
                elif known.match(raw):
                    title = raw
                if title is not None:
                    r = _role(re.sub(r"^\d+(?:\.\d+)*\.?\s*", "", title))
                    if r or is_chapter or (role == "references" and head):
                        role = r
                loc = doc["file"] + (f", page {pg['page']}" if pg["page"] else f", line {i}")
                out.append({"text": line, "chapter": chapter, "role": role, "loc": loc, "is_chapter": is_chapter, "is_heading": title is not None, "title": title})
        out.append({"text": "", "chapter": chapter, "role": role, "loc": doc["file"], "is_chapter": False, "is_heading": False, "title": None})
    return out


def _load_template(template):
    if not template:
        return None
    p = Path(str(template))
    if not p.suffix:
        p = ROOT / "templates" / "thesis" / f"{Path(str(template)).name}.yaml"
        if not p.exists():
            raise PhdriError("file_not_found", f"No thesis template '{template}'.", "Copy templates/thesis/generic.yaml, edit it and pass its path.")
        import yaml

        return validate(yaml.safe_load(p.read_text(encoding="utf-8")), "thesis-template")
    return validate(read_yaml(p), "thesis-template")


def _numbering(lines, add):
    caps = {"figure": {}, "table": {}}
    order = {"figure": [], "table": []}
    refs = defaultdict(list)
    in_list = False
    for l in lines:
        t = l["text"]
        if re.match(r"^\s*#*\s*(?:list of (?:figures|tables)|(?:table of )?contents)\s*$", t, re.I):
            in_list = True
        elif l["is_heading"]:
            in_list = False
        if in_list or re.search(r"\.{4,}\s*\d+\s*$", t):
            continue
        m = _CAPTION.match(t)
        if m:
            kind, num = "table" if m[1].lower().startswith("t") else "figure", m[2].replace("-", ".")
            if num in caps[kind]:
                add("error", "numbering", f"{kind.title()} {num} has two captions (first at {caps[kind][num]}).", l["loc"])
            else:
                caps[kind][num] = l["loc"]
                order[kind].append((num, l))
        for r in _REF.finditer(t[m.end():] if m else t):
            kind = "table" if r[1].lower().startswith("t") else "figure"
            nums = [r[2].replace("-", ".")] + ([r[3].replace("-", ".")] if r[3] else [])
            for num in nums:
                if num[0].isdigit() or "." in num:
                    refs[(kind, num)].append(l["loc"])
    for kind, seq in order.items():
        last: dict = {}
        for num, l in seq:
            parts = num.split(".")
            if len(parts) > 2 or not parts[-1].isdigit():
                continue
            prefix, n = ".".join(parts[:-1]), int(parts[-1])
            if prefix.isdigit() and l["chapter"] and int(prefix) != l["chapter"]:
                add("warning", "numbering", f"{kind.title()} {num} appears in chapter {l['chapter']}.", l["loc"])
            want = last.get(prefix, 0) + 1
            if n != want:
                label = f"{prefix}.{want}" if prefix else str(want)
                add("error", "numbering", f"{kind.title()} {num} found where {kind.title()} {label} was expected.", l["loc"])
            last[prefix] = max(n, last.get(prefix, 0))
        for num, loc in caps[kind].items():
            if (kind, num) not in refs:
                add("warning", "cross_reference", f"{kind.title()} {num} is never mentioned in the text.", loc)
    for (kind, num), locs in refs.items():
        if num not in caps[kind] and any(caps.values()):
            add("error", "cross_reference", f"The text refers to {kind.title()} {num}, which has no caption.", locs[0])
    return {k: len(v) for k, v in caps.items()}


_VERDICT = r"(?:is |was |are |were )?(?:not |partly |partially |fully |only |clearly )*(?:supported|rejected|confirmed|accepted|refuted|retained|upheld|answered|tested)"


def _states(key: str, text: str) -> bool:
    """Does this line say what a hypothesis claims, and not only name it or give its result?"""
    n = rf"(?:H|Hypothesis)\s*-?{re.escape(key[1:])}"
    t = re.sub(r"[*_`]", "", text).strip()
    said = rf"\b{n}\)?\s*(?:\([^)]*\)\s*)?(?::|\b(?:states?|predicts?|holds|proposes?|posits?|claims?|assumes?|expects?|says)\b)\s*(?!{_VERDICT})(?:\S+\s+){{3,}}\S+"
    begins = rf"^(?:[-•|]\s*|\d+[.)]\s*)?{n}\s*(?:[.|–—-])\s*(?!{_VERDICT})(?:\S+\s+){{3,}}\S+"
    before = rf"\b(?:expect|hypothesi[sz]e|predict|propose|assume)\w*\b.{{15,}}\b{n}\b"
    return any(re.search(rx, t, re.I) for rx in (said, begins, before))


def _alignment_roles(lines) -> list:
    """The part each line belongs to. Results chapters often carry the name of their subject ("4 Detection under drift (RQ1)"): a chapter without a usual name between methods and discussion counts as results."""
    out, body, past = [], False, False
    for l in lines:
        t = l["title"]
        if t is not None:
            top = l["is_chapter"] or bool(re.match(r"^\s*#\s", l["text"]) and (re.match(r"\d+\.?\s", t) or _IDS.search(t)))
            known = _role(re.sub(r"^\d+(?:\.\d+)*\.?\s*", "", t))
            if known:
                body, past = False, past or known == "methods"
                if known in ("discussion", "conclusion", "references"):
                    past = False
            elif top:
                body = past and not re.match(r"appendi", t, re.I)
        out.append("results" if body else l["role"])
    return out


def _alignment(lines, add):
    alias = {"objective": "RO", "research objective": "RO", "hypothesis": "H", "research question": "RQ"}
    seen, first = defaultdict(set), {}
    where = _alignment_roles(lines)
    for l, role in zip(lines, where):
        for m in _IDS.finditer(l["text"]):
            if m[1] == "h":
                continue
            key = f"{alias.get(m[1].lower(), m[1].upper())}{m[2].lower()}"
            seen[key].add(role or "other")
            first.setdefault(key, l["loc"])
    roles = set(where)
    table = []
    for key in sorted(seen, key=lambda k: (re.sub(r"\d.*", "", k), int(re.search(r"\d+", k)[0]), k)):
        row = {"id": key, **{r: r in seen[key] or (r == "results" and "discussion" in seen[key]) for r in ("methods", "results", "conclusion")}}
        table.append(row)
        gone = [r for r in ("methods", "results", "conclusion") if r in roles and not row[r]]
        if gone:
            add("warning", "alignment", f"{key} is not mentioned in: {', '.join(gone)}.", first[key])
        if re.match(r"H\d", key) and not any(_states(key, l["text"]) for l in lines):
            add("warning", "alignment", f"{key} is named, but no sentence was found that states it. Say what it claims before giving its result.", first[key])
    if not table:
        add("info", "alignment", "No numbered objectives, questions or hypotheses were found (such as RQ1), so alignment was not traced.", None)
    return table


def _acronyms(lines, add):
    defined, used = {}, {}
    for i, l in enumerate(lines):
        if l["role"] == "references" or l["is_heading"]:
            continue
        t = l["text"]
        for m in re.finditer(r"((?:[A-Za-z][\w-]*[ ]){1,9})\(([A-Z][A-Za-z]*[A-Z]s?)\)", t):
            ac = m[2].rstrip("s")
            words = [w for w in re.split(r"[ -]", m[1].strip()) if w]
            initials = "".join(w[0] for w in words).lower()
            small = "".join(w[0] for w in words if w.lower() not in ("of", "the", "and", "for", "in", "to")).lower()
            if initials.endswith(ac.lower()) or small.endswith(ac.lower()):
                if ac in defined:
                    if defined[ac][1] != l["chapter"] or l["chapter"] is None:
                        sev = "info"
                    else:
                        sev = "warning"
                    add(sev, "acronyms", f"{ac} is defined more than once (first at {defined[ac][2]}).", l["loc"])
                else:
                    defined[ac] = (i, l["chapter"], l["loc"])
        for m in re.finditer(r"(?<![\w-])[A-Z]{2,6}(?=s?\b)(?![\w-]*\d)", t):
            if m[0] not in _KNOWN and not t.strip().isupper():
                used.setdefault(m[0], (i, l["loc"], 0))
                used[m[0]] = (*used[m[0]][:2], used[m[0]][2] + 1)
    for ac, (i, loc, n) in used.items():
        if ac in defined and defined[ac][0] > i:
            add("warning", "acronyms", f"{ac} is used before it is defined (defined at {defined[ac][2]}).", loc)
        elif ac not in defined and n >= 2:
            add("info", "acronyms", f"{ac} is used {n} times but no definition was found.", loc)


def _samples(lines, add):
    found = defaultdict(list)
    for l in lines:
        if l["role"] in ("references", "literature"):
            continue
        for m in re.finditer(r"\bN\s*=\s*(\d[\d,]*)|\b(\d[\d,]*)\s+(participants|respondents|patients|interviewees|interviews|students|teachers|firms|households)\b", l["text"]):
            found[m[3] or "N"].append((int((m[1] or m[2]).replace(",", "")), l["loc"]))
    for unit, hits in found.items():
        values = sorted({v for v, _ in hits})
        if len(values) > 1:
            where = "; ".join(f"{v} at {next(x for n, x in hits if n == v)}" for v in values[:6])
            add("warning", "sample_size", f"Different counts for '{unit}': {where}. Confirm that each is a different group or stage.", hits[0][1])


def _docx_format(path, fmt, add):
    from .common import need

    docx = need("docx", "python-docx")
    d, name = docx.Document(str(path)), Path(path).name
    if fmt.get("margins_cm"):
        for i, s in enumerate(d.sections, 1):
            for side, want in fmt["margins_cm"].items():
                got = getattr(s, f"{side}_margin")
                if got is not None and abs(got.cm - want) > .1:
                    add("warning", "format", f"Section {i} {side} margin is {got.cm:.2f} cm; the template asks for {want} cm.", name)
    normal = d.styles["Normal"]
    body = [p for p in d.paragraphs if p.text.strip() and not (p.style.name or "").startswith(("Heading", "Title", "Caption", "TOC", "List"))]
    if fmt.get("font"):
        fonts = {r.font.name or (p.style.font.name if p.style else None) or normal.font.name for p in body for r in p.runs if r.text.strip()} - {None}
        wrong = sorted(f for f in fonts if f.lower() != fmt["font"].lower())
        if wrong:
            add("warning", "format", f"Body text uses {', '.join(wrong)}; the template asks for {fmt['font']}.", name)
    if fmt.get("font_size_pt"):
        sizes = {(r.font.size or (p.style.font.size if p.style else None) or normal.font.size) for p in body for r in p.runs if r.text.strip()} - {None}
        wrong = sorted(s.pt for s in sizes if abs(s.pt - fmt["font_size_pt"]) > .1)
        if wrong:
            add("warning", "format", f"Body text uses size {wrong}; the template asks for {fmt['font_size_pt']} pt.", name)
    if fmt.get("line_spacing"):
        sp = [p.paragraph_format.line_spacing or (p.style.paragraph_format.line_spacing if p.style else None) or normal.paragraph_format.line_spacing for p in body]
        n = sum(isinstance(x, float) and abs(x - fmt["line_spacing"]) > .05 for x in sp)
        if n:
            add("warning", "format", f"{n} body paragraph(s) do not use {fmt['line_spacing']} line spacing.", name)
        if any(x is None for x in sp):
            add("info", "format", "Some paragraphs inherit line spacing that could not be read. Check them in Word.", name)


def check(files, template=None, refs=None) -> dict:
    """Check one file or an ordered list of chapter files."""
    files = [files] if isinstance(files, (str, Path)) else list(files)
    if not files:
        raise PhdriError("invalid_input", "Give at least one thesis file.")
    files = [check_path(f) for f in files]
    tpl, findings = _load_template(template), []

    def add(severity, name, message, location):
        findings.append({"severity": severity, "check": name, "message": message, "location": location})

    lines = _lines(files)
    text = "\n".join(l["text"] for l in lines)
    if not text.strip():
        raise PhdriError("no_text", "No text could be read from the thesis files.")
    chapters = [(l["chapter"], l) for l in lines if l["is_chapter"]]
    # a table of contents repeats headings; keep each chapter's last appearance only if numbers restart
    nums = [n for n, _ in chapters if n]
    if len(nums) != len(set(nums)):
        half = len(nums) // 2
        if nums[:half] == nums[half:]:
            chapters, nums = chapters[half:], nums[half:]
        else:
            add("error", "chapter_order", f"Repeated chapter numbers: {sorted({n for n in nums if nums.count(n) > 1})}.", None)
    if nums and nums != list(range(nums[0], nums[0] + len(nums))) and len(nums) == len(set(nums)):
        add("error", "chapter_order", f"Chapters appear in the order {nums}.", None)
    if nums and nums[0] != 1 and len(files) == 1:
        add("info", "chapter_order", f"The first chapter found is {nums[0]}.", None)
    chapter_set = set(nums)
    for l in lines:
        if not l["is_chapter"] and chapter_set:
            for m in re.finditer(r"\b[Cc]hapter\s+(\d+)\b", l["text"]):
                if int(m[1]) not in chapter_set:
                    add("warning", "cross_reference", f"The text refers to Chapter {m[1]}, which was not found in the supplied files.", l["loc"])
        for m in _PLACE.finditer(l["text"]):
            if not (m[0].isupper() and set(m[0]) == {"X"} and re.search(r"\bX{2,}[IV]", l["text"])):
                add("error", "placeholder", f"Unfinished text: '{m[0]}'.", l["loc"])
    captions = _numbering(lines, add)
    alignment = _alignment(lines, add)
    _acronyms(lines, add)
    _samples(lines, add)
    body = " ".join(l["text"] for l in lines if l["role"] != "references").lower()
    uk = {a: n for a, b in _SPELL if (n := len(re.findall(rf"\b{a}", body))) and a != "programme"}
    us = {b: n for a, b in _SPELL if a != "programme" and (n := len(re.findall(rf"\b{b}(?!u)", body)))}
    if uk and us:
        add("warning", "spelling", f"Mixed spelling: UK {dict(uk)} and US {dict(us)}. Quotations and names may be legitimate.", None)
    words = len(re.findall(r"\b\w[\w'’-]*\b", body))
    if tpl:
        heads = [norm_text(re.sub(r"^\d+(?:\.\d+)*\.?\s*", "", l["title"] or "")) for l in lines if l["is_heading"]]
        heads += [norm_text(l["text"]) for l in lines if 0 < len(l["text"].strip()) < 60]
        for s in tpl.get("required_sections", []):
            names = s.get("any_of") or [s["name"]]
            if not any(h == norm_text(n) or (len(norm_text(n)) > 6 and h.startswith(norm_text(n))) for h in heads for n in names):
                add("error" if s.get("required", True) else "info", "required_section", f"Section '{s['name']}' was not found.", None)
        lim = tpl.get("word_limit") or {}
        if lim.get("max") and words > lim["max"]:
            add("error", "word_limit", f"About {words} words; the limit is {lim['max']}.", None)
        if lim.get("min") and words < lim["min"]:
            add("info", "word_limit", f"About {words} words; the template minimum is {lim['min']}.", None)
        ab = _abstract_words(lines)
        if tpl.get("abstract_max_words") and ab and ab > tpl["abstract_max_words"]:
            add("error", "word_limit", f"The abstract has about {ab} words; the limit is {tpl['abstract_max_words']}.", None)
        if tpl.get("format"):
            for f in files:
                if f.suffix.lower() == ".docx":
                    _docx_format(f, tpl["format"], add)
                else:
                    add("info", "format", "Page format can only be checked in DOCX files.", f.name)
    citation = None
    if refs is not None:
        from . import citations

        records = citations.load_references(refs) if isinstance(refs, (str, Path)) else refs
        # a heading must not run into an author name at the start of the next line
        prose = "\n".join("" if l["is_heading"] and l["role"] != "references" else l["text"] for l in lines)
        citation = citations.check_citations(prose, records)
    rank = {"error": 0, "warning": 1, "info": 2}
    findings.sort(key=lambda f: rank[f["severity"]])
    counts = {s: sum(f["severity"] == s for f in findings) for s in rank}
    return clean({"files": [f.name for f in files], "words_excluding_references": words, "chapters": nums, "captions": captions, "objective_alignment": alignment, "citations": citation,
                  "counts": counts, "findings": findings, "template": tpl.get("name") if tpl else None,
                  "not_checked": ([] if refs is not None else ["citations against the reference list (no references file given)"]) + ([] if tpl else ["institution format (no template given)"]) +
                                 ["whether claims are true or arguments hold", "captions and numbers produced by Word fields that hold no stored text"],
                  "note": "Pattern-based checks: each finding needs the author's judgement, and no findings does not mean no problems."})


def _abstract_words(lines) -> int:
    n, on = 0, False
    for l in lines:
        t = l["text"].strip().lstrip("# ")
        if l["is_heading"] or l["is_chapter"]:
            on = bool(re.match(r"abstract\b", t, re.I))
        elif on:
            n += len(t.split())
    return n
