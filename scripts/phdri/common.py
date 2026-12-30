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


MAX_UNZIPPED = 1024 ** 3
_ZIPPED = {".docx", ".xlsx", ".pptx", ".zip"}


def max_mb() -> float:
    raw = os.environ.get("PHDRI_MAX_FILE_MB", "").strip() or "100"
    try:
        v = float(raw)
        if 0 < v < 1e6:
            return v
    except ValueError:
        pass
    raise PhdriError("bad_setting", f"PHDRI_MAX_FILE_MB is '{raw[:20]}' and must be a number above 0.", "Example: PHDRI_MAX_FILE_MB=200")


def check_size(p: Path) -> Path:
    """Refuse a folder, a file above the limit, and an Office or ZIP file that expands to more than 1 GB."""
    if not p.is_file():
        raise PhdriError("not_a_file", f"'{p}' is a folder, not a file.")
    size, limit = p.stat().st_size, max_mb()
    if size > limit * 1024 ** 2:
        raise PhdriError("file_too_large", f"'{p.name}' is {size / 1024 ** 2:.0f} MB; the limit is {limit:.0f} MB.", "Split the file or raise PHDRI_MAX_FILE_MB.")
    if p.suffix.lower() in _ZIPPED and size:
        import zipfile

        try:
            with zipfile.ZipFile(p) as z:
                if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
                    raise PhdriError("file_too_large", f"'{p.name}' expands to more than 1 GB.")
        except PhdriError:
            raise
        except Exception as exc:  # damaged files raise more types than BadZipFile
            raise PhdriError("corrupt_file", f"'{p.name}' is not a valid {'ZIP' if p.suffix.lower() == '.zip' else 'Office'} file.",
                             "It may be password-protected or an old .doc/.xls file; save it again in the current format.") from exc
    return p


def child_env(keys: bool = False) -> dict:
    """Environment for a program that is started from here. Keys and passphrases stay out unless the researcher's own script may need them; the passphrase of the record always stays out."""
    secret = re.compile(r"KEY|TOKEN|SECRET|PASS|CREDENTIAL|AUTH", re.I)
    return {k: v for k, v in os.environ.items() if k != "PHDRI_PASSPHRASE" and (keys or not secret.search(k))}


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
    p = check_size(check_path(path))
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except ValueError as exc:  # also wrong encoding, and numbers with thousands of digits
        raise PhdriError("bad_json", f"'{p.name}' is not valid JSON: {str(exc)[:200]}") from exc
    except RecursionError as exc:
        raise PhdriError("bad_json", f"'{p.name}' is nested too deeply.") from exc


def _expanded(node, seen: dict, open_: set) -> int:
    """Number of values after every alias is written out. A few lines can stand for billions."""
    k = id(node)
    if k in open_:
        raise PhdriError("bad_yaml", "The YAML refers to itself.")
    if k not in seen:
        open_.add(k)
        kids = node.value if isinstance(node.value, list) else []
        seen[k] = 1 + sum(_expanded(c, seen, open_) for x in kids for c in (x if isinstance(x, tuple) else (x,)))
        open_.discard(k)
    return seen[k]


def read_yaml(path):
    yaml = need("yaml", "PyYAML")
    p = check_size(check_path(path))
    try:
        text = p.read_text(encoding="utf-8-sig")
        node = yaml.compose(text, Loader=yaml.SafeLoader)
        if node is not None and _expanded(node, {}, set()) > 1_000_000:
            raise PhdriError("bad_yaml", f"'{p.name}' expands to more than a million values.")
        return yaml.safe_load(text)
    except (yaml.YAMLError, UnicodeDecodeError) as exc:
        raise PhdriError("bad_yaml", f"'{p.name}' is not valid YAML: {str(exc)[:300]}") from exc
    except RecursionError as exc:
        raise PhdriError("bad_yaml", f"'{p.name}' is nested too deeply.") from exc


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
