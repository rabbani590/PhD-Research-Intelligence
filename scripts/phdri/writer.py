"""Write a simple text document as .md or .docx. Used by every command that drafts a document."""
from __future__ import annotations

import re

from .common import PhdriError, check_path, need, sha256, write_atomic

BLANK = re.compile(r"\[TO COMPLETE[^\]]*\]")


ITALIC = re.compile(r"(?<![\w*])\*(?=[^\s*])([^*\n]*[^\s*])\*(?![\w*])")  # *words*, and not 2 * 3 or * p < .05


def blank(what: str) -> str:
    """A gap that only the researcher can fill."""
    return f"[TO COMPLETE: {what}]"


def fill(value, what: str) -> str:
    v = "; ".join(map(str, value)) if isinstance(value, (list, tuple)) else str(value).strip() if value not in (None, "") else ""
    return v or blank(what)


def cell(v) -> str:
    return re.sub(r"\s+", " ", "" if v is None else "; ".join(map(str, v)) if isinstance(v, (list, tuple)) else str(v)).replace("|", "\\|")


def table(rows: list[dict], cols: dict | list) -> list[str]:
    """Rows as a Markdown table. cols is a list of keys, or {key: heading}."""
    cols = cols if isinstance(cols, dict) else {c: c.replace("_", " ").capitalize() for c in cols}
    return ["| " + " | ".join(cols.values()) + " |", "|" + "---|" * len(cols), *("| " + " | ".join(cell(r.get(c)) for c in cols) + " |" for r in rows), ""]


def write(lines: list[str] | str, out) -> dict:
    """Write Markdown lines to a new .md or .docx file and list the gaps that are left."""
    text = lines if isinstance(lines, str) else "\n".join(lines)
    dst = check_path(out, must_exist=False)
    if dst.suffix.lower() not in (".md", ".docx"):
        raise PhdriError("bad_format", "Documents are written as .md or .docx.")
    if dst.exists():
        raise PhdriError("would_overwrite", f"'{dst.name}' already exists.", "Choose a new file name.")
    if dst.suffix.lower() == ".md":
        write_atomic(dst, text.rstrip() + "\n")
    else:
        _docx(text, dst)
    gaps = list(dict.fromkeys(BLANK.findall(text)))
    return {"file": str(dst), "sha256": sha256(dst), "to_complete": [g[14:-1].strip() for g in gaps]}


def save(dst, text: str):
    """Write a finished report as .md or .docx."""
    if dst.suffix.lower() == ".docx":
        _docx(text.replace("&lt;", "<"), dst)
        return dst
    return write_atomic(dst, text)


def report_path(out, what: str):
    """Check the name of a report: .md or .docx, and nothing there yet."""
    dst = check_path(out, must_exist=False)
    if dst.suffix.lower() not in (".md", ".docx"):
        raise PhdriError("bad_format", f"The {what} is written as .md or .docx.", "Give a file name that ends in .docx for Word, or in .md.")
    if dst.exists():
        raise PhdriError("would_overwrite", f"'{dst.name}' already exists.", "Choose a new file name.")
    return dst


def _runs(par, text):
    for i, bit in enumerate(re.split(r"\*\*(.+?)\*\*", text.replace("\\|", "|"))):
        for k, part in enumerate(ITALIC.split(bit)):
            for j, piece in enumerate(re.split(f"({BLANK.pattern})", part)):
                if piece:
                    r = par.add_run(piece)
                    r.bold, r.italic = i % 2 == 1 or None, k % 2 == 1 or None
                    if j % 2:
                        r.font.highlight_color = 7  # yellow, so that no gap is overlooked


def _docx(text, dst):
    docx = need("docx", "python-docx")
    d, rows = docx.Document(), []

    def flush():
        if rows:
            t = d.add_table(rows=0, cols=len(rows[0]), style="Table Grid")
            for n, r in enumerate(rows):
                for c, v in zip(t.add_row().cells, r):
                    _runs(c.paragraphs[0], f"**{v}**" if n == 0 and v else v)
            rows.clear()
            d.add_paragraph()

    for line in text.splitlines():
        if line.startswith("|"):
            if not re.fullmatch(r"[|\s:-]+", line):
                rows.append([c.strip() for c in re.split(r"(?<!\\)\|", line)[1:-1]])
            continue
        flush()
        if m := re.match(r"(#{1,4}) (.*)", line):
            d.add_heading(m[2], len(m[1]) - 1)
        elif m := re.match(r"\s*- (?:\[( |x)\] )?(.*)", line):
            _runs(d.add_paragraph(style="List Bullet"), ({" ": "☐ ", "x": "☑ "}.get(m[1], "")) + m[2])
        elif m := re.match(r"\d+\. (.*)", line):
            _runs(d.add_paragraph(style="List Number"), m[1])
        elif line.startswith("> "):
            _runs(d.add_paragraph(style="Quote"), line[2:])
        elif line.strip():
            _runs(d.add_paragraph(), line)
    flush()
    dst.parent.mkdir(parents=True, exist_ok=True)
    d.save(dst)
