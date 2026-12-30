"""Research presentations and posters as real PowerPoint files, with timing and a quality review.

A slide with a numeric result needs a source, in the same way as a report. Text that would not fit is refused, not shrunk out of sight.
"""
from __future__ import annotations

import re
from pathlib import Path

from .common import PhdriError, check_path, clean, need, read_json, validate
from .report import number

INK, SOFT, PALE, WHITE = "191919", "5A5A5A", "F1F4F8", "FFFFFF"
ACCENT, FONT, WPM = "#1b64be", "Calibri", 130
SIZES = {"A0": (33.11, 46.81), "A0-landscape": (46.81, 33.11), "A1": (23.39, 33.11), "A1-landscape": (33.11, 23.39), "48x36in": (48, 36)}
_BLANK = re.compile(r"\[[A-Z][^\]\n]{5,}\]")
_CITED = re.compile(r"\bsource\b|\bdoi\b|https?://|ILLUSTRATIVE|\((?:[^()]*\D)?(?:19|20)\d{2}[a-z]?\)|\[\d+(?:[,\u2013-]\s*\d+)*\]|\bown (?:data|analysis|work|figure)\b", re.I)

OUTLINES = {
    "conference": [("Title", .5, "Title, name, affiliation, event"), ("The problem in one sentence", 1.5, "Who is affected and what is not known"), ("What this study asked", 1, "One question or aim"), ("How it was done", 2.5, "Design, material and analysis, enough to judge the result"),
                   ("Main result", 4, "One finding for each slide, with a figure"), ("What it means and what it does not", 2.5, "Interpretation, limits, other explanations"), ("Take-away", 1, "The one sentence to remember, and contact details")],
    "seminar": [("Title", .5, "Title, name, affiliation"), ("Why this matters", 4, "Background for people outside the field"), ("What is known and disputed", 5, "Key studies, with citations"), ("Question and approach", 3, "Aim, theory or framework"), ("Method", 7, "Design, material, analysis, choices made and rejected"),
                ("Results", 13, "Findings in the order of the questions"), ("Discussion", 6, "Meaning, contrary evidence, limits"), ("Open questions for the audience", 3, "Where advice would help"), ("Summary", 1.5, "Answers to the question")],
    "defence": [("Title", .5, "Thesis title, candidate, supervisors, date"), ("Problem and gap", 2.5, "What was missing, with the search behind it"), ("Research questions", 1.5, "Exactly as worded in the thesis"), ("Framework and design", 3, "Why this approach and not another"), ("Data and methods", 3, "Material, analysis, ethics approval with its reference"),
                ("Findings", 7, "One part for each research question"), ("Contribution", 2, "To knowledge, method and practice"), ("Limitations", 1.5, "What the thesis cannot claim"), ("Conclusion", 1, "Answers to each question"), ("Backup: detail for questions", 0, "Extra tables, robustness checks, definitions")],
}


def outline(kind: str, minutes: float) -> dict:
    """A starting spec whose times add up to the slot. Every text is a marked blank for the researcher."""
    if kind not in OUTLINES:
        raise PhdriError("invalid_input", f"Unknown type '{kind}'.", "Use " + ", ".join(OUTLINES) + ". For a poster, start from templates/poster-spec.json.")
    if not 3 <= minutes <= 240:
        raise PhdriError("invalid_input", "minutes must be between 3 and 240, without question time.")
    parts, slides = OUTLINES[kind], []
    unit = minutes / sum(m for _, m, _ in parts)
    for name, m, hint in parts:
        t = m * unit
        n = max(1, round(t / 1.5)) if m > 1 else 1
        if name == "Title":
            title_minutes = round(t, 1)
            continue
        for i in range(n):
            slides.append({"title": f"[State the message: {name.lower()}{f', part {i + 1}' if n > 1 else ''}]", "bullets": [f"[{hint}]"], "notes": "[What you will say]", "minutes": round(t / n, 1), **({"backup": True} if not m else {})})
    return {"spec": {"type": kind, "title": "[Title]", "author": "[Name]", "affiliation": "[Affiliation]", "minutes": minutes, "slides": slides, "references": []}, "slides": len(slides) + 1, "title_minutes": title_minutes,
            "note": "Check the time limit and question time with the organiser. The split is a common pattern, not a rule; adapt it to the field."}


# ---- measuring text

def _lines(text, width_in, size, bold=False) -> int:
    """Wrapped lines, estimated a little wide so that real text fits."""
    per = max(4, width_in * 72 / (size * (.53 if bold else .5)))
    n = 0
    for para in str(text).split("\n"):
        used, count = 0, 1
        for w in para.split():
            k = len(w) + sum(ord(c) > 0x2E80 for c in w)  # East Asian characters are twice as wide
            while k > per:
                count, k, used = count + 1, k - per, 0
            if used and used + 1 + k > per:
                count, used = count + 1, k
            else:
                used += k + (1 if used else 0)
        n += count
    return n


def _height(paras, width_in, size, gap=.35, bold=False) -> float:
    return sum(_lines(p, width_in, size, bold) * size * 1.2 + size * gap for p in paras) / 72


def _fit(paras, width, height, sizes, where, bold=False):
    for s in sizes:
        if _height(paras, width, s, bold=bold) <= height:
            return s
    raise PhdriError("too_much_text", f"{where}: the text does not fit at {sizes[-1]} points.", "Split it over two slides, or move detail to the notes.")


# ---- drawing

class Draw:
    def __init__(self, width, height, accent):
        pptx = need("pptx", "python-pptx")
        from pptx.dml.color import RGBColor
        from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
        from pptx.util import Inches, Pt

        self.In, self.Pt, self.RGB, self.AL, self.AN = Inches, Pt, RGBColor.from_string, PP_ALIGN, MSO_ANCHOR
        self.accent = accent.lstrip("#").upper()
        if _contrast(self.accent, WHITE) < 4.5:
            raise PhdriError("low_contrast", f"The accent colour #{self.accent} is too light for white text on it.", "Choose a darker colour; contrast must be at least 4.5.")
        p = self.prs = pptx.Presentation()
        kx, ky = Inches(width) / p.slide_width, Inches(height) / p.slide_height
        for holder in (p.slide_master, *p.slide_layouts):  # keep the built-in layouts usable at the new size
            for s in holder.placeholders:
                if s._element.spPr.xfrm is not None:
                    s.left, s.width, s.top, s.height = int(s.left * kx), int(s.width * kx), int(s.top * ky), int(s.height * ky)
        p.slide_width, p.slide_height = Inches(width), Inches(height)
        self.w, self.h = width, height

    def slide(self, layout=5, fill=None):
        s = self.prs.slides.add_slide(self.prs.slide_layouts[layout])
        if fill:
            s.background.fill.solid()
            s.background.fill.fore_color.rgb = self.RGB(fill)
        return s

    def place(self, shape, x, y, w, h):
        shape.left, shape.top, shape.width, shape.height = (self.In(v) for v in (x, y, w, h))
        return shape

    def write(self, shape, paras, size, color=INK, bold=False, align=None, anchor=None, bullet=False, gap=.35):
        tf = shape.text_frame
        tf.word_wrap = True
        tf.auto_size = None
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = anchor or self.AN.TOP
        for i, text in enumerate(paras):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            r = p.add_run()
            r.text = str(text)
            r.font.size, r.font.bold, r.font.name, r.font.color.rgb = self.Pt(size), bold, FONT, self.RGB(color)
            p.alignment = align if align is not None else self.AL.LEFT
            p.space_after, p.space_before, p.line_spacing = self.Pt(size * gap), self.Pt(0), 1.0
            pr = p._p.get_or_add_pPr()
            from lxml import etree

            ns = "http://schemas.openxmlformats.org/drawingml/2006/main"
            for old in pr.findall(f"{{{ns}}}buNone") + pr.findall(f"{{{ns}}}buChar"):
                pr.remove(old)
            if bullet:
                ind = int(self.Pt(size * .9))
                pr.set("marL", str(ind))
                pr.set("indent", str(-ind))
                etree.SubElement(pr, f"{{{ns}}}buChar").set("char", "\u2022")
            else:
                pr.set("marL", "0")
                pr.set("indent", "0")
                etree.SubElement(pr, f"{{{ns}}}buNone")
        return shape

    def text(self, slide, x, y, w, h, paras, size, name=None, **kw):
        b = slide.shapes.add_textbox(*(self.In(v) for v in (x, y, w, h)))
        if name:
            b.name = name
        return self.write(b, [paras] if isinstance(paras, str) else paras, size, **kw)

    def box(self, slide, x, y, w, h, fill):
        b = slide.shapes.add_shape(1, *(self.In(v) for v in (x, y, w, h)))
        b.fill.solid()
        b.fill.fore_color.rgb = self.RGB(fill)
        b.line.fill.background()
        b._element.remove(b._element.find("{http://schemas.openxmlformats.org/presentationml/2006/main}style"))  # the default style adds a shadow
        b.name = "Background panel"
        return b

    def picture(self, slide, fig, x, y, w, h):
        """Fit inside the box, keep the proportions and centre it. Returns the drawn height."""
        path, ratio = fig["_path"], fig["_ratio"]
        pw = min(w, h * ratio)
        pic = slide.shapes.add_picture(str(path), self.In(x + (w - pw) / 2), self.In(y), self.In(pw), self.In(pw / ratio))
        pic._element.nvPicPr.cNvPr.set("descr", fig["alt"])
        return pw / ratio

    def table(self, slide, t, x, y, w, size, heights):
        g = slide.shapes.add_table(len(t["rows"]) + 1, len(t["columns"]), *(self.In(v) for v in (x, y, w, sum(heights))))
        g._element.nvGraphicFramePr.cNvPr.set("descr", t.get("caption") or "Table: " + ", ".join(t["columns"]))
        tb = g.table
        tb.horz_banding = False
        for i, h in enumerate(heights):
            tb.rows[i].height = self.In(h)
        for c, cw in enumerate(_col_widths(t, w)):
            tb.columns[c].width = self.In(cw)
        for r, row in enumerate([t["columns"], *t["rows"]]):
            for c, v in enumerate(row):
                cell = tb.cell(r, c)
                cell.fill.solid()
                cell.fill.fore_color.rgb = self.RGB(self.accent if r == 0 else PALE if r % 2 == 0 else WHITE)
                num = r and all(_isnum(q[c]) for q in t["rows"])
                self.write(cell, ["" if v is None else v], size, color=WHITE if r == 0 else INK, bold=r == 0, gap=0, align=self.AL.RIGHT if num or (r == 0 and all(_isnum(q[c]) for q in t["rows"])) else None)
                cell.vertical_anchor = self.AN.MIDDLE
                pad = self.Pt(size * .45)
                cell.margin_left = cell.margin_right = pad
                cell.margin_top = cell.margin_bottom = self.Pt(size * .25)
        return g


def _isnum(v):
    return v is None or isinstance(v, (int, float)) or bool(re.fullmatch(r"\s*[<>=]?\s*[-\u2212+]?[\d.,]+\s*%?\s*", str(v)))


def _col_widths(t, w):
    need_ = [max(4, *(min(40, len(str(r[c] if r[c] is not None else ""))) for r in [t["columns"], *t["rows"]])) for c in range(len(t["columns"]))]
    return [w * n / sum(need_) for n in need_]


def _row_heights(t, w, size):
    cw = _col_widths(t, w)
    return [max(_lines("" if v is None else v, cw[c] - size * .9 / 72, size, True) for c, v in enumerate(r)) * size * 1.2 / 72 + size * .5 / 72 + .04 for r in [t["columns"], *t["rows"]]]


def _prepare(spec):
    """Check figures, tables and sources before anything is drawn."""
    problems, Image = [], need("PIL.Image", "Pillow")
    for i, s in enumerate(spec.get("slides") or spec.get("sections"), 1):
        name = s.get("title") or s["heading"]
        if f := s.get("figure"):
            p = check_path(f["path"])
            try:
                with Image.open(p) as im:
                    f["_ratio"], fmt = im.width / im.height, im.format
            except Exception as exc:
                raise PhdriError("bad_format", f"'{p.name}' is not a picture that can be used.", "Use PNG or JPEG.") from exc
            if fmt not in ("PNG", "JPEG", "GIF", "BMP", "TIFF"):
                raise PhdriError("bad_format", f"PowerPoint files cannot hold '{fmt}' pictures.", "Use PNG or JPEG.")
            f["_path"] = p
        if (t := s.get("table")) and any(len(r) != len(t["columns"]) for r in t["rows"]):
            raise PhdriError("invalid_input", f"'{name}': every table row needs {len(t['columns'])} values.")
        words = " ".join([name, s.get("text", ""), *s.get("bullets", []), *(b for k in ("left", "right") if k in s for b in [s[k]["heading"], *s[k]["bullets"]])])
        if (m := number(words)) and not s.get("source") and "ILLUSTRATIVE" not in words:
            problems.append(f"{i} '{name[:40]}' ({m[0]})")
    if problems:
        raise PhdriError("unsourced_number", "Numeric results without a source: " + "; ".join(problems[:8]), "Add 'source' to the slide or section, or write ILLUSTRATIVE in its text if the number is an invented example. SIMULATED results need the run or file as their source.")


def timing(spec: dict) -> dict:
    rows = [{"slide": i, "title": s["title"], "note_words": (w := len(re.sub(_BLANK, "", s.get("notes", "")).split())), "speaking_minutes": round(w / WPM, 1), "planned_minutes": s.get("minutes")}
            for i, s in enumerate(spec["slides"], 2) if not s.get("backup")]
    total, planned, slot = sum(r["note_words"] for r in rows) / WPM, sum(r["planned_minutes"] or 0 for r in rows), spec.get("minutes")
    adv = [f"Slide {r['slide']} has no notes." for r in rows if not r["note_words"]]
    if slot and total > slot:
        adv.append(f"The notes take about {total:.1f} minutes to say; the slot is {slot:g}.")
    if slot and planned > slot + .5:
        adv.append(f"The planned times add up to {planned:g} minutes; the slot is {slot:g}.")
    if slot and len(rows) > slot * 1.5:
        adv.append(f"{len(rows)} slides in {slot:g} minutes leaves less than 40 seconds for each.")
    return clean({"slides": rows, "speaking_minutes": round(total, 1), "planned_minutes": round(planned, 1), "slot_minutes": slot, "advice": adv,
                  "note": f"Estimated at {WPM} words a minute, without pauses, demonstrations or questions. Time a real rehearsal."})


def build(spec: dict, out) -> dict:
    validate(spec, "deck")
    import copy

    spec, dst = copy.deepcopy(spec), check_path(out, must_exist=False)
    if dst.suffix.lower() != ".pptx":
        raise PhdriError("bad_format", "Presentations are written as .pptx.")
    if dst.exists():
        raise PhdriError("would_overwrite", f"'{dst.name}' already exists.", "Choose a new file name.")
    _prepare(spec)
    d, n = (_poster if spec["type"] == "poster" else _deck)(spec)
    c = d.prs.core_properties
    c.title, c.author, c.comments = spec["title"], spec.get("author", ""), ""
    dst.parent.mkdir(parents=True, exist_ok=True)
    d.prs.save(str(dst))
    res = {"file": str(dst), "slides": n, "review": review(dst, spec.get("minutes"))}
    if spec["type"] != "poster":
        res["timing"] = timing(spec)
    left = sorted(set(_BLANK.findall(str({k: v for k, v in spec.items() if k != "references"}))))
    if left:
        res["unfinished"] = left[:20]
    return res


def build_file(path, out) -> dict:
    spec, base = read_json(path), Path(path).expanduser().resolve().parent
    for s in (spec.get("slides") or spec.get("sections") or []) if isinstance(spec, dict) else []:
        f = s.get("figure") if isinstance(s, dict) else None
        if isinstance(f, dict) and f.get("path") and not Path(f["path"]).is_absolute():
            f["path"] = str(base / f["path"])  # figure paths are relative to the spec file
    return build(spec, out)


def _deck(spec):
    d = Draw(13.333, 7.5, spec.get("accent", ACCENT))
    X, W = .75, 11.833
    byline = [x for x in (spec.get("author"), spec.get("affiliation")) if x]
    s = d.slide(0, d.accent)
    size = _fit([spec["title"]], W, 2.5, (46, 42, 38, 34, 30), "Title", True)
    d.write(d.place(s.shapes.title, X, 1.3, W, 2.7), [spec["title"]], size, WHITE, True, anchor=d.AN.BOTTOM)
    sub = s.placeholders[1]
    lines = [x for x in (spec.get("subtitle"), *byline, ", ".join(filter(None, [spec.get("event"), spec.get("date")]))) if x]
    if lines:
        d.write(d.place(sub, X, 4.35, W, 2.3), lines, _fit(lines, W, 2.3, (24, 22, 20, 18), "Title slide details"), WHITE)
    else:
        sub._element.getparent().remove(sub._element)
    short = spec.get("author", "")
    n = 1
    for sl in spec["slides"]:
        n += 1
        where = f"Slide {n} '{sl['title'][:40]}'"
        if sl.get("section"):
            s = d.slide(5, PALE)
            d.write(d.place(s.shapes.title, X, 2.4, W, 1.9), [sl["title"]], _fit([sl["title"]], W, 1.9, (40, 36, 32), where, True), d.accent, True, anchor=d.AN.BOTTOM)
            if sl.get("text"):
                d.text(s, X, 4.5, W, 1.6, sl["text"], _fit([sl["text"]], W, 1.6, (24, 22, 20, 18), where), color=INK)
        else:
            s = d.slide()
            z = _fit([sl["title"]], W, 1.05, (32, 30, 28, 26), where, True)
            y = 1.35 if _lines(sl["title"], W, z, True) == 1 else 1.8
            d.write(d.place(s.shapes.title, X, .5, W, y - .75), [sl["title"]], z, INK, True)
            _content(d, s, sl, X, y, W, 6.55 - y, where)
        src = "; ".join(dict.fromkeys(filter(None, [sl.get("source"), (sl.get("figure") or {}).get("source"), (sl.get("table") or {}).get("source")])))
        if src:
            if _lines(src, W - 1.5, 12) > 2:
                raise PhdriError("too_much_text", f"{where}: the source line is too long.", "Cite briefly, such as (Author, year), and put the full entry in 'references'.")
            d.text(s, X, 6.65, W - 1.5, .5, "Source: " + src, 12, "Source", color=SOFT, anchor=d.AN.BOTTOM)
        _number(d, s, X + W - 1.3, short, n)
        if sl.get("notes"):
            s.notes_slide.notes_text_frame.text = sl["notes"]
    refs, page = list(spec.get("references") or []), 0
    while refs:
        take = len(refs)
        while take > 1 and _height(refs[:take], W, 16) > 4.8:
            take -= 1
        n, page = n + 1, page + 1
        s = d.slide()
        d.write(d.place(s.shapes.title, X, .5, W, .9), ["References" + (f" ({page})" if page > 1 else "")], 32, INK, True)
        d.text(s, X, 1.6, W, 4.9, refs[:take], _fit(refs[:take], W, 4.9, (16, 14, 12), "References"), "References", color=INK)
        _number(d, s, X + W - 1.3, short, n)
        refs = refs[take:]
    return d, n


def _number(d, s, x, short, n):
    b = d.text(s, x, 6.9, 1.3, .25, str(n), 12, "Slide number", color=SOFT, align=d.AL.RIGHT, anchor=d.AN.BOTTOM)
    r = b.text_frame.paragraphs[0].runs[0]._r  # a live field, so that it follows when slides are moved
    r.tag = r.tag.replace("}r", "}fld")
    r.set("id", "{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}")
    r.set("type", "slidenum")


def _content(d, s, sl, x, y, w, h, where):
    sizes, paras = (26, 24, 22, 20, 18), ([sl["text"]] if sl.get("text") else [])
    bul = sl.get("bullets") or []
    if sl.get("left") or sl.get("right"):
        if not (sl.get("left") and sl.get("right")) or sl.get("figure") or sl.get("table") or bul:
            raise PhdriError("invalid_input", f"{where}: two columns need both 'left' and 'right', and no bullets, figure or table.")
        if paras:
            z = _fit(paras, w, 1.1, (22, 20, 18), where)
            d.text(s, x, y, w, 1.1, paras, z, color=INK)
            y, h = y + 1.3, h - 1.3
        cw = (w - .6) / 2
        z = min(_fit(sl[k]["bullets"], cw - .35, h - .7, (24, 22, 20, 18), where) for k in ("left", "right"))
        for k, cx in (("left", x), ("right", x + cw + .6)):
            d.text(s, cx, y, cw, .5, sl[k]["heading"], _fit([sl[k]["heading"]], cw, .55, (24, 22, 20, 18), where, True), color=d.accent, bold=True)
            d.text(s, cx, y + .7, cw, h - .7, sl[k]["bullets"], z, bullet=True)
        return
    if sl.get("table"):
        t = sl["table"]
        if sl.get("figure"):
            raise PhdriError("invalid_input", f"{where}: use one figure or one table on a slide.")
        top = 0
        if paras or bul:
            top = min(h * .4, _height(paras + bul, w - .35, 20) + .15)
            z = _fit(paras + bul, w - .35, top, (20, 18), where)
            d.text(s, x, y, w, top, paras + bul, z, bullet=bool(bul))
        cap = .4 if t.get("caption") else 0
        for z in (20, 18, 16, 14):
            hs = _row_heights(t, w, z)
            if sum(hs) <= h - top - cap:
                break
        else:
            raise PhdriError("too_much_text", f"{where}: the table does not fit.", "Show only the rows and columns that carry the message; keep the full table in a backup slide or handout.")
        if cap:
            d.text(s, x, y + top, w, cap, t["caption"], 16, "Caption", color=SOFT)
        d.table(s, t, x, y + top + cap, w, z, hs)
        return
    if sl.get("figure"):
        f = sl["figure"]
        fx, fw = (x, w) if not (paras or bul) else (x + w * .42, w * .58)
        if paras or bul:
            tw = w * .39
            d.text(s, x, y, tw, h, paras + bul, _fit(paras + bul, tw - .35, h, (24, 22, 20, 18), where), bullet=bool(bul))
        cap = _height([f["caption"]], fw, 14) + .1 if f.get("caption") else 0
        used = d.picture(s, f, fx, y, fw, h - cap)
        if cap:
            d.text(s, fx, y + used + .08, fw, cap, f["caption"], 14, "Caption", color=SOFT, align=d.AL.CENTER)
        return
    if paras and not bul:  # one statement, large
        d.text(s, x, y, w * .9, h, paras, _fit(paras, w * .9, h, (32, 28, 26, 24, 22, 20, 18), where), color=INK)
    elif bul:
        if paras:
            z = _fit(paras, w, 1.4, (24, 22, 20, 18), where)
            k = _height(paras, w, z) + .15
            d.text(s, x, y, w, k, paras, z, color=INK)
            y, h = y + k, h - k
        d.text(s, x, y, w, h, bul, _fit(bul, w - .4, h, sizes, where), bullet=True, gap=.5 if len(bul) < 5 else .35)


def _poster(spec):
    w, h = SIZES[spec.get("size", "A0")]
    d = Draw(w, h, spec.get("accent", ACCENT))
    k = min(w, h) / 33.11  # font sizes are set for A0 and scaled for other sizes
    m, gap = 1.1 * k, .8 * k
    cols = spec.get("columns") or (3 if w > h else 2)
    cw = (w - 2 * m - (cols - 1) * gap) / cols
    s = d.slide(5)
    by = [x for x in (", ".join(filter(None, [spec.get("author"), spec.get("affiliation")])), " | ".join(filter(None, [spec.get("event"), spec.get("contact")]))) if x]
    tz = _fit([spec["title"]], w - 2 * m, 3.4 * k, [z * k for z in (96, 88, 80, 72, 64, 56)], "Poster title", True)
    bz = 36 * k
    top = _height([spec["title"]], w - 2 * m, tz, bold=True) + _height(by, w - 2 * m, bz) + 1.5 * k
    s.shapes._spTree.insert(2, d.box(s, 0, 0, w, top, d.accent)._element)
    d.write(d.place(s.shapes.title, m, .7 * k, w - 2 * m, _height([spec["title"]], w - 2 * m, tz, bold=True)), [spec["title"]], tz, WHITE, True)
    if by:
        d.text(s, m, top - _height(by, w - 2 * m, bz) - .6 * k, w - 2 * m, _height(by, w - 2 * m, bz), by, bz, "Authors", color=WHITE)
    blocks = [dict(x) for x in spec["sections"]]
    if spec.get("references"):
        blocks.append({"heading": "References", "text": "\n".join(spec["references"]), "_small": True})
    y0, room = top + .8 * k, h - top - 1.6 * k

    def measure(b, z):
        pad = .5 * k if b.get("highlight") else 0
        iw, hz, bz_ = cw - 2 * pad, z * 1.35, z * (.7 if b.get("_small") else 1)
        parts = [("head", _height([b["heading"]], iw, hz, .3, True))]
        if b.get("text"):
            parts.append(("text", _height([b["text"]], iw, bz_)))
        if b.get("bullets"):
            parts.append(("bullets", _height(b["bullets"], iw - bz_ * .9 / 72, bz_)))
        if f := b.get("figure"):
            parts.append(("figure", min(iw / f["_ratio"], room * .45) + .2 * k))
        if t := b.get("table"):
            parts.append(("table", sum(_row_heights(t, iw, z * .8)) + .3 * k))
        cap = [x.get("caption") for x in (b.get("figure"), b.get("table")) if x and x.get("caption")]
        src = "; ".join(dict.fromkeys(filter(None, [b.get("source"), (b.get("figure") or {}).get("source"), (b.get("table") or {}).get("source")])))
        small = cap + (["Source: " + src] if src else [])
        if small:
            parts.append(("small", _height(small, iw, z * .7)))
        return parts, small, pad, sum(v for _, v in parts) + 2 * pad

    def share(z):
        """Fill the columns in reading order with the smallest possible tallest column."""
        hs = [measure(b, z)[3] for b in blocks]

        def pack(limit):
            out, cur, used = [], [], 0
            for i, v in enumerate(hs):
                extra = v + (.55 * k if cur else 0)
                if cur and used + extra > limit:
                    out.append(cur)
                    cur, used, extra = [], 0, v
                cur.append(i)
                used += extra
            return out + [cur]

        lo, hi = max(hs), sum(hs) + .55 * k * len(hs)
        for _ in range(30):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if len(pack(mid)) <= cols else (mid, hi)
        return pack(hi), hi, hs

    for z in [v * k for v in (56, 52, 48, 44, 40, 38, 36, 34, 32, 30, 28, 26, 24)]:
        plan, tall, hs = share(z)
        if tall <= room:
            break
    else:
        raise PhdriError("too_much_text", "The poster text does not fit at a readable size.", "Cut the text. Around 300 to 600 words with large figures is easier to read at a distance.")
    for c, col in enumerate(plan):
        x, y = m + c * (cw + gap), y0
        spare = room - sum(hs[i] for i in col)
        space = min(1.6 * k, spare / max(1, len(col) - 1)) if len(col) > 1 else 0
        for i in col:
            b = blocks[i]
            parts, small, pad, tot = measure(b, z)
            if pad:
                d.box(s, x, y, cw, tot, PALE)
            iy, ix, iw, bz_ = y + pad, x + pad, cw - 2 * pad, z * (.7 if b.get("_small") else 1)
            for kind, ph in parts:
                if kind == "head":
                    d.text(s, ix, iy, iw, ph, b["heading"], z * 1.35, color=d.accent, bold=True, gap=.3)
                elif kind in ("text", "bullets"):
                    d.text(s, ix, iy, iw, ph, b[kind], bz_, bullet=kind == "bullets")
                elif kind == "figure":
                    d.picture(s, b["figure"], ix, iy, iw, ph - .2 * k)
                elif kind == "table":
                    d.table(s, b["table"], ix, iy, iw, z * .8, _row_heights(b["table"], iw, z * .8))
                else:
                    d.text(s, ix, iy, iw, ph, small, z * .7, "Caption", color=SOFT)
                iy += ph
            y += tot + space
    return d, 1


# ---- reviewing any PowerPoint file

def _lum(rgb):
    v = [int(rgb[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    r, g, b = (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in v)
    return .2126 * r + .7152 * g + .0722 * b


def _contrast(a, b) -> float:
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + .05) / (y + .05)


def _solid(fill):
    try:
        return str(fill.fore_color.rgb) if fill.type == 1 else None
    except (AttributeError, TypeError):
        return None


def _runs(shape):
    if getattr(shape, "has_table", False) and shape.has_table:
        for row in shape.table.rows:
            for c in row.cells:
                yield from ((r, p, _solid(c.fill)) for p in c.text_frame.paragraphs for r in p.runs)
    elif shape.has_text_frame:
        own = _solid(shape.fill) if hasattr(shape, "fill") else None
        yield from ((r, p, own) for p in shape.text_frame.paragraphs for r in p.runs)


def _walk(shapes):
    for s in shapes:
        if s.shape_type == 6:
            yield from _walk(s.shapes)
        else:
            yield s


def review(path, minutes: float | None = None) -> dict:
    """Check a deck or poster made in any program. Findings are prompts for judgement."""
    pptx = need("pptx", "python-pptx")
    p = check_path(path)
    if p.suffix.lower() != ".pptx":
        raise PhdriError("unsupported_type", "The review reads .pptx files.", "Save .ppt, Keynote or Google Slides files as .pptx first.")
    try:
        prs = pptx.Presentation(str(p))
        W, H = prs.slide_width, prs.slide_height
        slides = list(prs.slides)
    except Exception as exc:
        raise PhdriError("corrupt_file", f"'{p.name}' could not be read as a presentation ({type(exc).__name__}).", "Open it in PowerPoint and save a fresh copy.") from exc
    poster = W / 914400 > 20
    k = min(W, H) / 914400 / 33.11 if poster else 1
    body_min, small_min, max_words = (24 * k, 16 * k, 800) if poster else (18, 12, 75)
    found, rows, titles, unknown = [], [], {}, {"size": 0, "contrast": 0}
    add = lambda n, kind, detail: found.append({"slide": n, "kind": kind, "detail": detail})
    for n, sl in enumerate(slides, 1):
        words, tiny, small, faint, pics, texts = 0, [], [], [], 0, []
        back = _solid(sl.background.fill) if sl._element.cSld.bg is not None else None
        hidden = sl._element.get("show") == "0"
        for s in _walk(sl.shapes):
            if None not in (s.left, s.top, s.width, s.height) and s.shape_type != 6:
                over = max(-s.left, -s.top, s.left + s.width - W, s.top + s.height - H)
                if over > W * .005:
                    add(n, "off_slide", f"'{s.name}' runs {over / 914400:.2f} in past the edge.")
            if s.shape_type == 13 or s._element.tag.endswith("}pic"):
                pics += 1
                alt = s._element.nvPicPr.cNvPr.get("descr") or ""
                if len(alt.strip()) < 5 or re.fullmatch(r"\S+\.(png|jpe?g|gif|tiff?)", alt.strip(), re.I):
                    add(n, "no_alt_text", f"'{s.name}' has no useful alternative text.")
            t = "\n".join(q.text_frame.text for r in s.table.rows for q in r.cells) if getattr(s, "has_table", False) and s.has_table else s.text_frame.text if s.has_text_frame else ""
            if not t.strip():
                continue
            texts.append(t)
            num = "type=\"slidenum\"" in str(s._element.xml)
            words += 0 if num else len(t.split())
            foot = num or s.name in ("Source", "Caption", "References") or bool(re.match(r"\s*(source|note|figure|table|fig\.|references)\b", t, re.I))
            for r, para, fill in _runs(s):
                if not r.text.strip():
                    continue
                size = r.font.size or para.font.size
                if size is None:
                    unknown["size"] += 1
                elif size.pt + .01 < small_min:
                    tiny.append(size.pt)
                elif size.pt + .01 < body_min and not foot and not (getattr(s, "has_table", False) and s.has_table and size.pt >= 14 * k):
                    small.append(size.pt)
                try:
                    ink = str(r.font.color.rgb) if r.font.color and r.font.color.type == 1 else None
                except AttributeError:
                    ink = None
                ground = fill or back or (WHITE if s.shape_type == 19 else None)
                if ink is None or ground is None and not (back is None and _plain_master(sl)):
                    unknown["contrast"] += 1
                else:
                    under = fill or _behind(sl, s) or back or WHITE
                    big = size is not None and (size.pt >= 24 or size.pt >= 18.5 and r.font.bold)
                    if (c := _contrast(ink, under)) < (3 if big else 4.5):
                        faint.append((round(c, 1), r.text[:30]))
        whole = " ".join(texts)
        refs = bool(re.match(r"\s*(references|bibliography)", whole, re.I))
        title = sl.shapes.title.text_frame.text.strip() if sl.shapes.title is not None else ""
        if not title:
            add(n, "no_title", "The slide has no title, which screen readers and the outline use.")
        elif title in titles and not refs:
            add(n, "repeated_title", f"Same title as slide {titles[title]}: '{title[:50]}'.")
        titles.setdefault(title, n)
        if tiny:
            add(n, "tiny_text", f"Text at {min(tiny):g} points. Few people in the room can read it.")
        if small and not refs:
            add(n, "small_text", f"Main text at {min(small):g} points; aim for {body_min:.0f} or more.")
        if words > max_words and not refs:
            add(n, "too_many_words", f"{words} words. People read or listen, not both.")
        if faint:
            add(n, "low_contrast", f"'{faint[0][1]}' has a contrast of {min(faint)[0]}; {len(faint)} place(s).")
        if (m := number(whole)) and not refs and not _CITED.search(whole):
            add(n, "unsourced_number", f"'{m[0]}' has no source on the slide.")
        if pics and not _CITED.search(whole):
            add(n, "uncited_figure", "A picture has no source or 'own data' note on the slide.")
        if _BLANK.search(whole):
            add(n, "unfinished", f"A blank is left: {_BLANK.search(whole)[0][:60]}")
        note = sl.notes_slide.notes_text_frame.text.strip() if sl.has_notes_slide and sl.notes_slide.notes_text_frame is not None else ""
        if not note and not poster and not refs and n > 1 and not hidden:
            add(n, "no_notes", "No speaker notes.")
        rows.append({"slide": n, "title": title[:80], "words": words, "pictures": pics, "note_words": len(note.split()), "hidden": hidden})
    if minutes and not poster:
        shown = [r for r in rows if not r["hidden"] and not re.match(r"(references|bibliography|backup)", r["title"], re.I)]
        if len(shown) > minutes * 1.5:
            add(None, "too_many_slides", f"{len(shown)} slides in {minutes:g} minutes. Backup slides can be hidden so that they are not counted.")
        spoken = sum(r["note_words"] for r in shown) / WPM
        if spoken > minutes:
            add(None, "too_long", f"The notes take about {spoken:.1f} minutes; the slot is {minutes:g}.")
    tally: dict = {}
    for f in found:
        tally[f["kind"]] = tally.get(f["kind"], 0) + 1
    return clean({"file": p.name, "format": "poster" if poster else "slides", "size_in": [round(W / 914400, 2), round(H / 914400, 2)], "slides": rows, "findings": found, "counts": tally,
                  "not_checked": [f"Text size could not be read for {unknown['size']} piece(s) of text and contrast for {unknown['contrast']}; they use the template's own settings.",
                                  "Charts, animations, text inside pictures and whether the content is right were not checked."],
                  "note": "Limits are working guidance for a projected talk, not rules. Look at every slide yourself."})


def _plain_master(sl) -> bool:
    return sl.slide_layout.slide_master._element.cSld.bg is None or _solid(sl.slide_layout.slide_master.background.fill) in (None, WHITE)


def _behind(sl, s):
    """Fill of the nearest solid shape drawn earlier that covers this one."""
    hit = None
    for q in sl.shapes:
        if q.shape_id == s.shape_id:
            break
        if q.shape_type == 1 and None not in (q.left, s.left) and q.left <= s.left and q.top <= s.top and q.left + q.width >= s.left + s.width and q.top + q.height >= s.top + s.height:
            hit = _solid(q.fill) or hit
    return hit
