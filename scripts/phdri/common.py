"""Errors, file safety and provenance helpers used by every module."""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import math
import os
import re
import tempfile
from pathlib import Path


class PhdriError(Exception):
    """An expected failure that the user can act on."""

    def __init__(self, code: str, message: str, hint: str = ""):
        super().__init__(message)
        self.code, self.message, self.hint = code, message, hint

    def as_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "hint": self.hint}


def need(module: str, package: str | None = None):
    """Import an optional dependency, or explain how to install it."""
    import importlib

    try:
        return importlib.import_module(module)
    except ImportError as exc:
        raise PhdriError("missing_dependency", f"Python package '{package or module}' is not installed.",
                         f"Run: python -m pip install {package or module}") from exc


def allowed_roots() -> list[Path]:
    raw = os.environ.get("PHDRI_ALLOWED_ROOTS", "")
    return [Path(p).expanduser().resolve() for p in raw.split(os.pathsep) if p.strip()]


def check_path(path, must_exist: bool = True) -> Path:
    """Resolve a path (following links) and enforce PHDRI_ALLOWED_ROOTS when it is set."""
    if not str(path).strip():
        raise PhdriError("bad_path", "No file path was given.")
    p = Path(path).expanduser().resolve()
    roots = allowed_roots()
    if roots and not any(p == r or r in p.parents for r in roots):
        raise PhdriError("path_not_allowed", f"'{p}' is outside the allowed folders.",
                         "Add its folder to PHDRI_ALLOWED_ROOTS, or move the file.")
    if must_exist and not p.exists():
        raise PhdriError("file_not_found", f"No file at '{p}'.", "Check the path and try again.")
    return p


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def write_atomic(path, text: str) -> Path:
    p = check_path(path, must_exist=False)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".phdri-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        os.replace(tmp, p)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return p


def read_json(path):
    p = check_path(path)
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise PhdriError("bad_json", f"'{p.name}' is not valid JSON: {exc}") from exc


def read_yaml(path):
    yaml = need("yaml", "PyYAML")
    p = check_path(path)
    try:
        return yaml.safe_load(p.read_text(encoding="utf-8-sig"))
    except yaml.YAMLError as exc:
        raise PhdriError("bad_yaml", f"'{p.name}' is not valid YAML: {exc}") from exc


def validate(data, schema_name: str):
    """Validate against schemas/<name>.schema.json."""
    from . import ROOT

    jsonschema = need("jsonschema")
    schema = json.loads((ROOT / "schemas" / f"{schema_name}.schema.json").read_text(encoding="utf-8"))
    errors = sorted(jsonschema.Draft202012Validator(schema).iter_errors(data), key=lambda e: list(map(str, e.path)))
    if errors:
        where = "/".join(map(str, errors[0].path)) or "(top level)"
        raise PhdriError("invalid_input", f"{schema_name}: {errors[0].message} at {where}",
                         f"{len(errors)} problem(s). See schemas/{schema_name}.schema.json.")
    return data


def safe_cell(value):
    """Stop text taken from documents being run as a formula by a spreadsheet."""
    if isinstance(value, str) and value.lstrip()[:1] in ("=", "+", "-", "@") and not _is_number(value):
        return "'" + value
    return value


def _is_number(v: str) -> bool:
    try:
        float(v)
        return True
    except ValueError:
        return False


def write_table(rows: list[dict], path, columns: list[str] | None = None) -> Path:
    """Write rows to .csv, .xlsx, .md or .json."""
    p = check_path(path, must_exist=False)
    cols = columns or list(dict.fromkeys(k for r in rows for k in r))
    text = lambda v: "; ".join(map(str, v)) if isinstance(v, (list, tuple)) else ("" if v is None else v)
    ext = p.suffix.lower()
    if ext == ".csv":
        import io

        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(cols)
        w.writerows([[safe_cell(text(r.get(c))) for c in cols] for r in rows])
        return write_atomic(p, "\ufeff" + buf.getvalue())
    if ext == ".xlsx":
        openpyxl = need("openpyxl")
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(cols)
        for r in rows:
            ws.append([safe_cell(text(r.get(c))) for c in cols])
        ws.freeze_panes = "A2"
        for i, c in enumerate(cols, 1):
            ws.cell(1, i).font = openpyxl.styles.Font(bold=True)
            ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = min(50, max(12, len(c) + 4))
        p.parent.mkdir(parents=True, exist_ok=True)
        wb.save(p)
        return p
    if ext == ".md":
        esc = lambda v: str(text(v)).replace("|", "\\|").replace("\n", " ")
        lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        lines += ["| " + " | ".join(esc(r.get(c)) for c in cols) + " |" for r in rows]
        return write_atomic(p, "\n".join(lines) + "\n")
    if ext == ".json":
        return write_atomic(p, json.dumps(clean(rows), indent=2, ensure_ascii=False))
    raise PhdriError("bad_format", f"Cannot write '{ext}' tables.", "Use .csv, .xlsx, .md or .json.")


def clean(obj):
    """Make a result strictly JSON-safe: numpy scalars become Python, NaN and infinity become null."""
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [clean(v) for v in obj]
    if isinstance(obj, Path):
        return str(obj)
    if hasattr(obj, "tolist"):
        return clean(obj.tolist())
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    if isinstance(obj, (dt.date, dt.datetime)):
        return obj.isoformat()
    return obj


def norm_text(s: str) -> str:
    import unicodedata

    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).casefold()
    return re.sub(r"[\W_]+", " ", s).strip()


def similarity(a: str, b: str) -> float:
    from difflib import SequenceMatcher

    a, b = norm_text(a), norm_text(b)
    return round(SequenceMatcher(None, a, b, autojunk=False).ratio(), 3) if a and b else 0.0
