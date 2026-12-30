"""Translation support: protect what must not change, keep terms constant, move text in and out of Word files, and compare source and translation.

This module translates nothing. Claude or a person translates; the checks show what was lost, added or changed.
"""
from __future__ import annotations

import csv
import io
import json
import re
from collections import Counter

from .common import PhdriError, check_path, clean, need, read_json, sha256, write_atomic, write_table
from .writer import table, write

LANG = {"en": "English", "hi": "Hindi", "te": "Telugu", "ar": "Arabic", "fr": "French", "de": "German", "es": "Spanish", "zh": "Chinese", "ja": "Japanese"}
SCRIPT = {"hi": "\u0900-\u097f", "te": "\u0c00-\u0c7f", "ar": "\u0600-\u06ff", "zh": "\u4e00-\u9fff", "ja": "\u3040-\u30ff\u4e00-\u9fff"}
RTL = {"ar"}
_DIG = {ord(c): str(i) for z in ("٠", "۰", "०", "౦", "０") for i, c in enumerate(chr(ord(z) + k) for k in range(10))}
_UNIT = r"(?:%|‰|°C|°F|°|K|kg|g|mg|µg|μg|ng|km|m|cm|mm|µm|μm|nm|ha|L|l|mL|ml|µL|μL|s|ms|min|h|Hz|kHz|MHz|GHz|N|kN|Pa|kPa|MPa|GPa|J|kJ|MJ|W|kW|MW|kWh|V|mV|A|mA|mol|mmol|µmol|M|mM|µM|dB|ppm|ppb|bpm|USD|EUR|INR|£|€|\$|₹)"
KINDS = [  # order matters: the first match keeps the text
    ("equation", re.compile(r"\$\$.+?\$\$|(?<![\\$\w])\$(?=[^\s$])[^$\n]{1,300}?(?<=[^\s$])\$(?!\d)|\\\[.+?\\\]|\\\(.+?\\\)|\\begin\{(equation|align|gather|multline)\*?\}.+?\\end\{\1\*?\}", re.S)),
    ("latex", re.compile(r"\\(?:cite\w*|ref|eqref|autoref|label|includegraphics)\*?(?:\[[^\]]*\])*\{[^}]*\}")),
    ("link", re.compile(r"https?://[^\s<>()\[\]\u3000-\u30ff\u4e00-\u9fff]+[^\s<>()\[\].,;:\u3000-\u30ff\u4e00-\u9fff]|\b10\.\d{4,9}/[^\s<>\[\]\u3000-\u30ff\u4e00-\u9fff]+[^\s<>\[\].,;:)\u3000-\u30ff\u4e00-\u9fff]")),
    ("code", re.compile(r"`[^`\n]+`")),
    ("citation", re.compile(r"\[\s*\d{1,3}(?:\s*[,;–-]\s*\d{1,3})*\s*\]|\((?:[^()]{0,60}?\s)?[^\W\d_][^()]{1,160}?,?\s(?:1[5-9]|20)\d\d[a-z]?(?:[^()]{0,120})\)|[（][^（）]{1,160}?(?:1[5-9]|20)\d\d[a-z]?[^（）]{0,120}[）]")),
    ("statistic", re.compile(r"(?<![\w])(?:p|P|r|R²|R2|t|F|z|Z|d|β|b|η²|ηp²|χ²|χ2|OR|HR|RR|M|SD|SE|CI|n|N|df|α|κ|ω)\s?(?:\(\s?[\d.,;\s]+\))?\s?[=<>≤≥]\s?[-−–]?(?:\d+(?:[.,]\d+)*|[.,]\d+)")),
]
TOKEN = re.compile(r"⟦(\d+)⟧")


def _lang(c):
    if c not in LANG:
        raise PhdriError("invalid_input", f"Unknown language '{c}'.", "Use: " + ", ".join(f"{k} ({v})" for k, v in LANG.items()))
    return c


def _spans(text):
    """Non-overlapping protected pieces: (start, end, kind)."""
    used, out = [], []
    for kind, rx in KINDS:
        for m in rx.finditer(text):
            if not any(a < m.end() and m.start() < b for a, b in used):
                used.append(m.span())
                out.append((*m.span(), kind))
    return sorted(out)


def protect(path, out, terms=None) -> dict:
    """Replace equations, citations, links, code and statistics by numbered marks before translation, and keep the pieces in a key file."""
    from .documents import read_text

    p = check_path(path)
    text = read_text(p)
    if TOKEN.search(text):
        raise PhdriError("invalid_input", "The text already contains ⟦ ⟧ marks.")
    keep, bits, last = [], [], 0
    for a, b, k in _spans(text):
        bits += [text[last:a], f"⟦{len(keep) + 1}⟧"]
        keep.append({"mark": len(keep) + 1, "kind": k, "text": text[a:b]})
        last = b
    dst = check_path(out, must_exist=False)
    if dst.exists() and dst.samefile(p):
        raise PhdriError("would_overwrite", "The source file is never overwritten.")
    write_atomic(dst, "".join([*bits, text[last:]]))
    key = write_atomic(dst.with_name(dst.name + ".key.json"), json.dumps({"source": p.name, "source_sha256": sha256(p), "pieces": keep}, ensure_ascii=False, indent=1))
    return {"file": str(dst), "key": str(key), "protected": dict(Counter(x["kind"] for x in keep)), "next": "Translate the file and leave every ⟦number⟧ as it is; it may move within its sentence. Then use 'translate restore'."}


def restore(path, key, out) -> dict:
    """Put the protected pieces back. Stops when a mark is missing, repeated or unknown."""
    from .documents import read_text

    text, K = read_text(check_path(path)), read_json(key)
    pieces = {x["mark"]: x["text"] for x in K.get("pieces") or []}
    text = re.sub(r"[⟦\[]\s*(\d+)\s*⟧|⟦\s*(\d+)\s*[⟧\]]", lambda m: f"⟦{m[1] or m[2]}⟧", text.translate(str.maketrans("〚〛", "⟦⟧")))
    text = TOKEN.sub(lambda m: f"⟦{int(m[1].translate(_DIG))}⟧", text)
    got = Counter(int(x) for x in TOKEN.findall(text))
    lost, twice, odd = sorted(set(pieces) - set(got)), sorted(k for k, n in got.items() if n > 1), sorted(set(got) - set(pieces))
    if lost or twice or odd:
        raise PhdriError("marks_changed", "; ".join(filter(None, [f"missing: {lost[:20]}" if lost else "", f"repeated: {twice[:20]}" if twice else "", f"unknown: {odd[:20]}" if odd else ""])), "Correct the translation. For missing marks the pieces are: " + "; ".join(pieces[k][:40] for k in lost[:5]))
    p = write_atomic(out, TOKEN.sub(lambda m: pieces[int(m[1])], text))
    return {"file": str(p), "restored": len(pieces)}


# ---- Word files

def _paras(doc):
    """Every paragraph once: body, tables (also nested), headers and footers."""
    yield from doc.element.body.iter(W + "p")
    for s in doc.sections:
        for part in (s.header, s.footer):
            if not part.is_linked_to_previous:
                yield from part._element.iter(W + "p")


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _held(p) -> str | None:
    """Why the text of a paragraph cannot be exchanged safely."""
    if any(e.tag.endswith("}oMath") or e.tag.endswith("}oMathPara") for e in p.iter()):
        return "equation"
    if any(e.tag in (W + "fldChar", W + "fldSimple", W + "instrText") for e in p.iter()):
        return "field, such as a citation, cross-reference or table of contents"
    if any(e.tag in (W + "footnoteReference", W + "endnoteReference") for e in p.iter()):
        return "note"
    if any(e.tag in (W + "ins", W + "del", W + "txbxContent") for e in p.iter()):
        return "tracked change or text box"
    return None


def pull(path, out) -> dict:
    """Write the text of a .docx as numbered segments for translation. Pictures, tables and layout stay in the file."""
    docx = need("docx", "python-docx")
    p = check_path(path)
    if p.suffix.lower() != ".docx":
        raise PhdriError("unsupported_type", "Only .docx files are read here.", "Use 'translate protect' for text and Markdown.")
    try:
        d = docx.Document(str(p))
    except Exception as exc:
        raise PhdriError("unreadable_file", f"'{p.name}' could not be read.") from exc
    seg, hand = [], []
    for i, q in enumerate(_paras(d)):
        t = "".join(e.text or "" if e.tag == W + "t" else "\t" if e.tag == W + "tab" else "\n" if e.tag == W + "br" else "" for e in q.iter() if e.tag in (W + "t", W + "tab", W + "br") and not (e.tag == W + "tab" and e.getparent().tag == W + "tabs"))
        if re.search(r"[^\W\d_]", t):
            why = _held(q)
            (hand if why else seg).append({"id": i, "source": t, **({"reason": why} if why else {"translation": ""})})
    if not seg and not hand:
        raise PhdriError("empty_file", "The document has no text.")
    write_atomic(out, json.dumps({"document": p.name, "document_sha256": sha256(p), "segments": seg, "by_hand": hand}, ensure_ascii=False, indent=1))
    return {"file": str(check_path(out)), "segments": len(seg), "by_hand": len(hand), "note": "Fill 'translation' for each segment. Paragraphs under 'by_hand' hold equations, fields or notes and stay as they are in the file: translate them in Word."}


def push(path, segments, out, target="en") -> dict:
    """Put translated segments into a copy of the .docx. Formatting inside a paragraph follows its first words."""
    docx = need("docx", "python-docx")
    from docx.oxml import OxmlElement

    _lang(target)
    p, S = check_path(path), read_json(segments)
    if S.get("document_sha256") != sha256(p):
        raise PhdriError("file_changed", "The document is not the one from which the segments were taken.", "Run 'translate pull' again.")
    dst = check_path(out, must_exist=False)
    if dst.exists():
        raise PhdriError("would_overwrite", f"'{dst.name}' already exists.")
    if dst.suffix.lower() != ".docx":
        raise PhdriError("bad_format", "The result is a .docx file.")
    d = docx.Document(str(p))
    want, done, mixed = {s["id"]: s for s in S.get("segments") or []}, 0, 0
    for i, q in enumerate(_paras(d)):
        s = want.get(i)
        if not s or not str(s.get("translation") or "").strip():
            continue
        if _held(q):
            raise PhdriError("file_changed", "A paragraph now holds an equation or field.")
        T = [e for e in q.iter(W + "t")]
        if len({tuple(c.tag for c in r.find(W + "rPr")) if r.find(W + "rPr") is not None else () for r in q.iter(W + "r") if r.find(W + "t") is not None}) > 1:
            mixed += 1
        for e in [x for x in q.iter() if x.tag == W + "br" or (x.tag == W + "tab" and x.getparent().tag == W + "r")]:
            e.getparent().remove(e)
        T[0].text = s["translation"]
        T[0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        for e in T[1:]:
            e.text = ""
        if target in RTL:
            pr = q.get_or_add_pPr()
            if pr.find(W + "bidi") is None:
                pr.insert_element_before(OxmlElement("w:bidi"), "w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents", "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment", "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr", "w:pPrChange")
            for r in q.iter(W + "r"):
                rp = r.get_or_add_rPr()
                if rp.find(W + "rtl") is None:
                    rp.append(OxmlElement("w:rtl"))
        done += 1
    dst.parent.mkdir(parents=True, exist_ok=True)
    d.save(str(dst))
    return {"file": str(dst), "sha256": sha256(dst), "translated": done, "left_untranslated": len(want) - done, "to_do_by_hand": [{"text": h["source"][:80], "reason": h["reason"]} for h in S.get("by_hand") or []][:50], "paragraphs_with_mixed_formatting": mixed, "note": "Bold or italic words inside a paragraph take the format of its first words: set them again in Word. Update the table of contents and captions there."}


# ---- terms

def _glossary(path) -> list[dict]:
    from .documents import read_text

    p = check_path(path)
    rows = read_json(p) if p.suffix.lower() == ".json" else list(csv.DictReader(io.StringIO(read_text(p))))
    if not isinstance(rows, list) or not rows or any(not isinstance(r, dict) or "source" not in r or "target" not in r for r in rows):
        raise PhdriError("invalid_input", "The glossary needs the columns source and target; also used: avoid, note, status.")
    return [{k: str(v or "").strip() for k, v in r.items() if k} for r in rows if str(r.get("source") or "").strip()]


_STOP = set("the a an of and or in on to for with by from at as is are was were be been this that these those it its their our we they which who than then not no can may also both between among each more most such into over under after before during using used use based study studies paper result results method methods table figure data however therefore thus while all any other new one two three first second per et al ie eg vs via within without about there here has have had do does did will would should could".split())


def terms(path, out, least=3) -> dict:
    """Candidate terms and abbreviations of an English source, for a glossary that a specialist fills in."""
    from .documents import full_text, load

    text = full_text(load(path))
    for _, rx in KINDS[:3]:
        text = rx.sub(" . ", text)
    abb = {}
    for m in re.finditer(r"((?:[\w'’-]+\s+){1,8})\(([A-Z][A-Za-z]{1,9}s?)\)", text):
        ws, k = m[1].split(), m[2].rstrip("s")
        n = len([c for c in k if c.isupper()])
        abb.setdefault(m[2], " ".join(ws[-max(n, 1):]))
    cnt, low = Counter(), re.findall(r"[^\W\d_][\w'’-]*|[.,;:()\n]", text)
    for n in (1, 2, 3):
        for i in range(len(low) - n + 1):
            g = [w.lower() for w in low[i:i + n]]
            if any(len(w) < 3 or w in _STOP or not re.match(r"[^\W\d_]", w) for w in g):
                continue
            cnt[" ".join(g)] += 1
    keep = {g: c for g, c in cnt.items() if c >= least and (" " in g or len(g) > 6)}
    keep = {g: c for g, c in keep.items() if not any(g != h and f" {g} " in f" {h} " and keep[h] >= .8 * c for h in keep)}
    rows = [{"source": a, "target": "", "avoid": "", "count": len(re.findall(rf"\b{re.escape(a)}\b", text)), "note": f"abbreviation of {f}", "status": "open"} for a, f in abb.items()] + [{"source": g, "target": "", "avoid": "", "count": c, "note": "", "status": "open"} for g, c in sorted(keep.items(), key=lambda x: (-x[1], x[0]))[:200]]
    if not rows:
        raise PhdriError("too_short", "No word group occurs often enough.", "Lower --least.")
    return {"file": str(write_table(rows, out, ["source", "target", "avoid", "count", "note", "status"])), "terms": len(rows), "abbreviations": len(abb), "note": "Fill 'target' from a published source in the field, and write the source in 'note'. Set status to agreed when a specialist has confirmed it."}


# ---- comparison

def _norm(s):
    return re.sub(r"[\u200e\u200f\u061c\u202a-\u202e\u2066-\u2069]", "", s.translate(_DIG)).replace("−", "-").replace("٫", ".").replace("٬", ",").replace("٪", "%").replace("％", "%").replace("\u202f", " ").replace("\xa0", " ").replace("＝", "=")


def _numbers(text, lang):
    """Numbers as values. In French and German the comma is the decimal sign; Spanish differs by country, so both readings are kept."""
    out = []
    for m in re.finditer(r"(?<![\w.])(?:\d{1,3}(?:[  ’']\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)*|(?<!\d)[.,]\d+)", _norm(text)):
        s = re.sub(r"[  ’']", "", m[0])
        r = set()
        for dec, th in {"fr": ((",", "."),), "de": ((",", "."),), "es": ((",", "."), (".", ","))}.get(lang, ((".", ","),)):
            t = s.replace(th, "") if re.fullmatch(rf"\d{{1,3}}(?:{re.escape(th)}\d{{3}})+(?:{re.escape(dec)}\d+)?", s) else s
            t = t.replace(dec, ".")
            try:
                r.add(float(t))
            except ValueError:
                pass
        if not r:  # section or version number
            r.add(s)
        out.append((m[0], r))
    return out


def _miss(a, b):
    """Items of a without a partner in b. Each item is (text, set of readings)."""
    left, lost = list(b), []
    for x in a:
        j = next((i for i, y in enumerate(left) if x[1] & y[1]), None)
        if j is None:
            lost.append(x[0])
        else:
            left.pop(j)
    return lost, [y[0] for y in left]


def _blocks(t):
    return [b.strip() for b in re.split(r"\n\s*\n", t.replace("\r\n", "\n")) if b.strip()]


def compare(source, target, src="en", tgt="en", glossary=None, out=None) -> dict:
    """What was lost, added or changed between a source and its translation: equations, citations, links, numbers, units, statistics, headings, tables, terms, paragraphs."""
    from .documents import full_text, load

    _lang(src), _lang(tgt)
    if src == tgt:
        raise PhdriError("invalid_input", "Source and target language are the same.")
    A, B = full_text(load(source)), full_text(load(target))
    if not A.strip() or not B.strip():
        raise PhdriError("empty_file", "One of the texts is empty.")
    prob = []
    add = lambda level, kind, what, items=(): prob.append({"level": level, "kind": kind, "problem": what, "items": [str(i)[:160] for i in items][:20], "count": len(items) or 1})
    PA, PB = _spans(A), _spans(B)
    sq = lambda s: re.sub(r"\s+", "", _norm(s))
    for k, name in (("equation", "Equations"), ("latex", "LaTeX commands"), ("link", "Links and DOIs"), ("code", "Code")):
        a, b = Counter(sq(A[i:j]) for i, j, q in PA if q == k), Counter(sq(B[i:j]) for i, j, q in PB if q == k)
        if a - b:
            add("error", k, f"{name} are missing or changed.", list((a - b).elements()))
        if b - a:
            add("error", k, f"{name} were added or changed.", list((b - a).elements()))

    def cit(T, P):
        c = Counter()
        for i, j, q in P:
            if q == "citation":
                x = _norm(T[i:j])
                c.update(re.findall(r"\d{1,3}" if x.startswith("[") else r"(?:1[5-9]|20)\d\d[a-z]?", x))
        return c

    yr = lambda T: Counter(re.findall(r"(?<!\d)(?:1[5-9]|20)\d\d[a-z]?(?![\d])", _norm(T)))
    ca, cb = cit(A, PA), cit(B, PB)
    lost = Counter({k: v for k, v in (ca - cb).items() if len(k) < 4 or yr(B)[k] < yr(A)[k]})
    if lost:
        add("error", "citation", "Citations are missing or changed (year or number).", list(lost.elements()))
    names = {w for i, j, q in PA if q == "citation" and not A[i] == "[" for w in re.findall(r"[A-Z][\w'’-]{2,}", A[i:j]) if w.lower() not in ("see", "table", "figure", "fig", "chapter")}
    if (gone := sorted(n for n in names if n not in B)) and tgt not in ("ar", "hi", "te", "zh", "ja"):
        add("warning", "citation", "Author names of citations were not found. Names stay as in the reference list.", gone)
    elif gone:
        add("note", "citation", "Author names of citations are not in Latin letters. Follow the rule of the university, and keep the reference list in the original.", gone)
    na, nb = _numbers(A, src), _numbers(B, tgt)
    lost, new = _miss(na, nb)
    if lost:
        add("error", "number", "Numbers of the source were not found in the translation. They may be written as words, or wrong.", lost)
    if new:
        add("warning", "number", "Numbers in the translation have no partner in the source.", new)
    un = lambda T: Counter(m[1].replace("μ", "µ") for m in re.finditer(rf"\d\s?({_UNIT})(?![\w])", _norm(T)))
    ua, ub = un(A), un(B)
    if ua != ub and (ua - ub or ub - ua):
        add("warning", "unit", "Units differ. Check whether a unit was translated, dropped or converted.", [f"{k}: {ua[k]} in the source, {ub[k]} in the translation" for k in sorted({*ua, *ub}) if ua[k] != ub[k]])
    st = lambda T: Counter(re.sub(r"\s", "", m[0]).replace(",", ".") for m in re.finditer(KINDS[5][1], _norm(T)))
    sa, sb = st(A), st(B)
    fix = lambda c: Counter({re.sub(r"([=<>≤≥]-?)\.", r"\g<1>0.", k): v for k, v in c.items()})
    if fix(sa) - fix(sb):
        add("error", "statistic", "Statistical results are missing or changed: symbol, sign or value.", list((fix(sa) - fix(sb)).elements()))
    hd = lambda T: [len(m[1]) for m in re.finditer(r"(?m)^(#{1,6})\s", T)]
    if hd(A) != hd(B):
        add("error", "structure", f"Headings differ: {len(hd(A))} in the source and {len(hd(B))} in the translation, or their levels changed.")
    tb = lambda T: [l.count("|") for l in T.splitlines() if l.strip().startswith("|")]
    if tb(A) != tb(B):
        add("error", "structure", "Tables differ in rows or columns.")
    im = lambda T: Counter(re.findall(r"!\[[^\]]*\]\(([^)]+)\)", T))
    if im(A) != im(B):
        add("error", "structure", "Figure links differ.", list(((im(A) - im(B)) + (im(B) - im(A))).elements()))
    a, b = _blocks(A), _blocks(B)
    if len(a) != len(b):
        add("error", "structure", f"The source has {len(a)} paragraphs and the translation {len(b)}. Text may be missing, or paragraphs were joined.")
    else:
        rat = [len(y) / len(x) for x, y in zip(a, b) if len(x) > 80]
        mid = sorted(rat)[len(rat) // 2] if rat else 1
        odd = [f"paragraph {i}: {x[:60]}" for i, (x, y) in enumerate(zip(a, b), 1) if len(x) > 80 and not .55 < len(y) / len(x) / mid < 1.8]
        if odd:
            add("warning", "omission", "Paragraphs are much shorter or longer than the others. Look for missing or added sentences.", odd)
        same = [f"paragraph {i}: {x[:60]}" for i, (x, y) in enumerate(zip(a, b), 1) if x == y and len(re.findall(r"[^\W\d_]{3,}", re.sub(r"\S*[/\\@]\S*", "", x))) > 6]
        if same:
            add("warning", "untranslated", "Paragraphs are identical in both texts.", same)
    if tgt in SCRIPT:
        latin = [x[:80] for x in _blocks(B) if len(re.findall(r"[A-Za-z]{3,}", re.sub(r"\S*[/\\@]\S*|\$[^$]+\$", "", x))) > 12 and not re.search(f"[{SCRIPT[tgt]}]", x)]
        if latin:
            add("warning", "untranslated", f"Paragraphs contain no {LANG[tgt]} letters.", latin)
    G = _glossary(glossary) if glossary else []
    used = []
    for g in G:
        n = len(re.findall(rf"(?<!\w){re.escape(g['source'])}(?:s|es)?(?!\w)", A, re.I))
        if not n or not g["target"]:
            continue
        m = B.lower().count(g["target"].lower())
        bad = [v for v in re.split(r"\s*;\s*", g.get("avoid") or "") if v and v.lower() in B.lower()]
        used.append({"source": g["source"], "target": g["target"], "in_source": n, "in_translation": m, "avoided_forms_found": bad})
        if not m:
            add("warning", "term", f"'{g['source']}' occurs {n} times, and the agreed '{g['target']}' was not found. Inflected forms are not recognised.")
        if bad:
            add("warning", "term", f"A form to avoid for '{g['source']}' was used.", bad)
    empty = [g["source"] for g in G if not g["target"]]
    if empty:
        add("note", "term", "Glossary terms have no agreed translation yet.", empty)
    lv = Counter(p["level"] for p in prob)
    r = {"languages": f"{LANG[src]} to {LANG[tgt]}", "source_sha256": sha256(check_path(source)), "translation_sha256": sha256(check_path(target)), "checked": {"equations": sum(k == "equation" for *_, k in PA), "citations": sum(ca.values()), "numbers": len(na), "statistics": sum(sa.values()), "paragraphs": len(a), "terms": len(used)}, "problems": prob, "errors": lv["error"], "warnings": lv["warning"], "terms": used, "nothing_found": not lv["error"] and not lv["warning"],
         "note": "This compares forms and not meaning. Negation, tone, technical sense and fluency need a person who knows both the language and the field. A machine translation is not a certified translation."}
    if out:
        r |= write([f"# Translation quality report: {r['languages']}", "", f"Source {check_path(source).name}, SHA-256 `{r['source_sha256'][:16]}…`. Translation {check_path(target).name}, SHA-256 `{r['translation_sha256'][:16]}…`.", "", "## Checked", "", *table([{"item": k, "in the source": v} for k, v in r["checked"].items()], ["item", "in the source"]), "## Findings", "",
                    *(table([{**p, "items": "; ".join(p["items"][:6])} for p in prob], ["level", "kind", "problem", "items"]) if prob else ["The comparison of forms found nothing.", ""]), "## Terms", "", *(table(used, ["source", "target", "in_source", "in_translation"]) if used else ["No glossary was used.", ""]), "## Reading by a person", "", *table([{"question": q, "answer": f"[TO COMPLETE: {q.lower()}]"} for q in ("Read in full by (name, both languages, field)", "Meaning, negation and hedging kept", "Terms confirmed by a specialist", "Doubtful passages and decisions", "Use of AI translation disclosed as required")], ["question", "answer"]), r["note"], ""], out)
    return clean(r)


def bilingual(source, target, out, src="en", tgt="en") -> dict:
    """Source and translation side by side, paragraph by paragraph."""
    from .documents import read_text

    _lang(src), _lang(tgt)
    a, b = _blocks(read_text(check_path(source))), _blocks(read_text(check_path(target)))
    if len(a) != len(b):
        raise PhdriError("paragraphs_differ", f"The source has {len(a)} paragraphs and the translation {len(b)}.", "Make them equal first, so that each paragraph stands beside its own translation.")
    strip = lambda t: re.sub(r"^#{1,6}\s+", "", t)
    return {**write(["# " + strip(a[0]) if a[0].startswith("#") else f"# {LANG[src]} and {LANG[tgt]}", "", *table([{"s": strip(x), "t": strip(y)} for x, y in zip(a, b)], {"s": LANG[src], "t": LANG[tgt]})], out), "paragraphs": len(a)}
