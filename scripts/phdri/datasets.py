"""Load, profile and clean research datasets. Originals are never modified."""
from __future__ import annotations

import re
from pathlib import Path

from .common import PhdriError, check_path, check_size, clean, need, now, sha256

_PII = {
    "name": r"^(?:full|first|last|sur|patient|participant|student)?[ _]?name$", "email": r"e-?mail", "phone": r"phone|mobile|telephone",
    "address": r"\baddress|post ?code|zip", "birth date": r"\bdob\b|birth", "national id": r"passport|aadhaar|ssn|national[ _]?id|nhs[ _]?n",
    "medical record": r"\bmrn\b|medical[ _]?record", "location": r"\blat(?:itude)?\b|\blon(?:gitude)?\b", "ip address": r"\bip[ _]?addr",
}
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)


def _separator(p, enc) -> str:
    """The separator used in the header line. pandas' own guess can pick a letter when a file has one column."""
    with open(p, encoding=enc, newline=None) as fh:
        head = next((l for l in fh if l.strip()), "")
    head = re.sub(r'"[^"]*"', "", head)
    return max(",;\t|", key=head.count) if any(c in head for c in ",;\t|") else ","


def _json_table(pd, p, ext):
    import json

    text = p.read_text(encoding="utf-8-sig")
    data = [json.loads(l) for l in text.splitlines() if l.strip()] if ext != ".json" else json.loads(text)
    if isinstance(data, dict):  # {"meta": …, "data": [...]}, or columns of equal length
        lists = [k for k, v in data.items() if isinstance(v, list) and v and isinstance(v[0], dict)]
        if len(lists) > 1:
            raise PhdriError("invalid_input", f"The file holds several tables: {lists}", "Save each table as its own file.")
        data = data[lists[0]] if lists else data
    if not (isinstance(data, list) and data and all(isinstance(r, dict) for r in data)) and not (isinstance(data, dict) and all(isinstance(v, list) for v in data.values())):
        raise PhdriError("invalid_input", "The JSON is not a table.", "Use a list of objects with the same keys.")
    return pd.json_normalize(data) if isinstance(data, list) else pd.DataFrame(data)


def _xml_table(pd, p):
    """The largest group of repeated elements becomes the rows; their attributes and simple children become the columns."""
    from collections import Counter

    ET = need("defusedxml.ElementTree", "defusedxml")
    root = ET.parse(p).getroot()
    best, name = None, None
    for parent in root.iter():
        if len(parent):
            t, n = Counter(c.tag for c in parent).most_common(1)[0]
            if n > 1 and (best is None or n > best[1]):
                best, name = (parent, n), t
    if not best:
        raise PhdriError("invalid_input", "The XML has no repeated elements that could be rows.")
    short = lambda t: re.sub(r"^\{.*?\}", "", t)
    rows = [{**r.attrib, **{short(c.tag): c.text for c in r if not len(c)}} for r in best[0] if r.tag == name]
    df = pd.DataFrame(rows)
    for c in df.columns:
        num = pd.to_numeric(df[c], errors="coerce")
        if num.notna().sum() == df[c].notna().sum() and not df[c].astype(str).str.match(r"^0\d").any():
            df[c] = num
    return df


def _sql_table(pd, p, ext, table):
    """One table of an SQLite file (opened read-only), or of an SQL dump that is run in memory with everything but tables and rows refused."""
    import sqlite3

    con = sqlite3.connect(":memory:") if ext == ".sql" else sqlite3.connect(f"{p.as_uri()}?mode=ro", uri=True)
    try:
        if ext == ".sql":
            allowed = {getattr(sqlite3, n) for n in ("SQLITE_CREATE_TABLE", "SQLITE_CREATE_INDEX", "SQLITE_INSERT", "SQLITE_TRANSACTION", "SQLITE_READ", "SQLITE_SELECT", "SQLITE_UPDATE", "SQLITE_REINDEX")}
            con.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY)
            text = re.sub(r"(?im)^\s*(?:SET|LOCK TABLES|UNLOCK TABLES|USE|/\*!).*?;\s*$", "", p.read_text(encoding="utf-8-sig"))
            try:
                con.executescript(text)
            except sqlite3.Error as exc:
                raise PhdriError("corrupt_file", f"The SQL dump could not be read: {str(exc)[:160]}", "Only CREATE TABLE and INSERT statements in standard SQL are read. Export the table as CSV if this fails.") from exc
            con.set_authorizer(lambda *_: sqlite3.SQLITE_OK)  # None does not switch it off before Python 3.11
        names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%'")]
        if not names:
            raise PhdriError("empty_file", "The database has no tables.")
        if table is None and len(names) > 1:
            raise PhdriError("choose_table", f"The database has several tables: {names}", "Name one with --sheet.")
        name = table or names[0]
        if name not in names:
            raise PhdriError("unknown_table", f"No table '{name}'.", f"Tables: {names}")
        return pd.read_sql_query('SELECT * FROM "' + name.replace('"', '""') + '"', con)
    finally:
        con.close()


def load_data(path, sheet=None):
    pd = need("pandas")
    p = check_size(check_path(path))
    ext = p.suffix.lower()
    try:
        if ext in (".csv", ".tsv", ".txt"):
            for enc in ("utf-8-sig", "cp1252"):
                try:
                    df = pd.read_csv(p, sep="\t" if ext == ".tsv" else _separator(p, enc), engine="python", encoding=enc)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                raise PhdriError("bad_encoding", f"'{p.name}' has an unknown text encoding.", "Save it as UTF-8 CSV.")
        elif ext == ".xlsx":
            df = pd.read_excel(p, sheet_name=sheet or 0)
        elif ext in (".json", ".jsonl", ".ndjson"):
            df = _json_table(pd, p, ext)
        elif ext == ".xml":
            df = _xml_table(pd, p)
        elif ext == ".parquet":
            need("pyarrow")
            df = pd.read_parquet(p)
        elif ext in (".db", ".sqlite", ".sqlite3", ".sql"):
            df = _sql_table(pd, p, ext, sheet)
        else:
            raise PhdriError("unsupported_type", f"'{ext}' datasets are not supported.", "Export SPSS, Stata or R data to CSV or XLSX.")
    except PhdriError:
        raise
    except Exception as exc:
        raise PhdriError("corrupt_file", f"'{p.name}' could not be read as data: {str(exc)[:160]}") from exc
    if df.empty:
        raise PhdriError("empty_file", f"'{p.name}' has no data rows.")
    df.columns = [str(c).strip() for c in df.columns]
    dup = df.columns[df.columns.duplicated()].tolist()
    if dup:
        raise PhdriError("duplicate_columns", f"Repeated column names: {dup}", "Give every column a unique name.")
    return df


def provenance(path, df, **extra) -> dict:
    import importlib.metadata as md
    import platform

    ver = {}
    for m in ("pandas", "numpy", "scipy", "statsmodels", "scikit-learn"):
        try:
            ver[m] = md.version(m)
        except md.PackageNotFoundError:
            pass
    out = {"rows": len(df), "columns": len(df.columns), "computed_at": now(), "python": platform.python_version(), "packages": ver, **extra}
    if path:
        out = {"dataset": Path(path).name, "dataset_sha256": sha256(check_path(path)), **out}
    return out


def _kind(s, pd) -> str:
    v = s.dropna()
    if v.empty:
        return "empty"
    if pd.api.types.is_bool_dtype(v) or v.nunique() == 2:
        return "binary"
    if pd.api.types.is_datetime64_any_dtype(v):
        return "datetime"
    if pd.api.types.is_numeric_dtype(v):
        whole = bool((v % 1 == 0).all())
        if whole and v.nunique() == len(v) and len(v) > 20 and v.is_monotonic_increasing:
            return "identifier"
        return "ordinal_or_count" if whole and v.nunique() <= 10 else "numeric"
    if v.nunique() == len(v) and len(v) > 20:
        return "identifier_or_text"
    return "categorical" if v.nunique() <= max(20, len(v) * 0.05) else "text"


def profile(path=None, df=None, sheet=None) -> dict:
    pd = need("pandas")
    df = load_data(path, sheet) if df is None else df
    cols, privacy, notes = [], [], []
    for c in df.columns:
        s = df[c]
        v, kind = s.dropna(), _kind(s, pd)
        info = {"column": c, "kind": kind, "missing": int(s.isna().sum()), "missing_pct": round(100 * float(s.isna().mean()), 2), "unique": int(v.nunique())}
        if kind in ("numeric", "ordinal_or_count") or (kind == "binary" and pd.api.types.is_numeric_dtype(v) and not pd.api.types.is_bool_dtype(v)):
            q1, med, q3 = v.quantile([.25, .5, .75])
            iqr = q3 - q1
            info |= {"mean": v.mean(), "sd": v.std(), "min": v.min(), "q1": q1, "median": med, "q3": q3, "max": v.max(), "skew": v.skew() if len(v) > 2 else None,
                     "iqr_outliers": int(((v < q1 - 1.5 * iqr) | (v > q3 + 1.5 * iqr)).sum()) if kind == "numeric" else None}
            codes = []
            for x in (-9999, -999, -99, -9, 99, 999, 9999):
                rest = v[v != x]
                if (v == x).any() and len(rest) and ((x < 0 <= rest.min()) or (x > 0 and x > 3 * max(abs(rest.max()), 1))):
                    codes.append(x)
            if codes:
                info["possible_missing_codes"] = codes
                notes.append(f"'{c}' contains {codes}, which may be missing-value codes.")
        elif kind in ("categorical", "binary"):
            info["levels"] = {str(k): int(n) for k, n in v.value_counts().head(20).items()}
            folded = v.astype(str).str.strip().str.casefold()
            if folded.nunique() < v.astype(str).nunique():
                notes.append(f"'{c}' has labels that differ only by case or spaces.")
        elif kind == "text":
            num = pd.to_numeric(v, errors="coerce").notna().mean()
            if num > .8:
                notes.append(f"'{c}' is mostly numeric but holds some text; check for typing errors.")
        for label, rx in _PII.items():
            if re.search(rx, c.replace("_", " ") if label != "name" else c, re.I):
                privacy.append({"column": c, "reason": f"column name suggests {label}"})
                break
        else:
            if len(v) and v.astype(str).head(200).map(lambda x: bool(_EMAIL.match(x))).mean() > .5:
                privacy.append({"column": c, "reason": "values look like email addresses"})
        if kind != "empty" and v.nunique() == 1:
            notes.append(f"'{c}' has a single value and carries no information.")
        cols.append(info)
    d = int(df.duplicated().sum())
    if d:
        notes.append(f"{d} fully duplicated row(s). Confirm that they are errors before removing them.")
    if privacy:
        notes.append("Possible personal data found. Confirm consent and pseudonymise before sharing or analysing further.")
    return clean({"columns": cols, "duplicate_rows": d, "complete_rows": int(df.dropna().shape[0]), "privacy_flags": privacy, "notes": notes,
                  "provenance": provenance(path, df)})


def missing(path=None, df=None, sheet=None) -> dict:
    """Describe missingness and test whether it relates to other recorded variables."""
    st = need("scipy.stats", "scipy")
    df = load_data(path, sheet) if df is None else df
    patterns = df.isna().astype(int).astype(str).agg("".join, axis=1).value_counts()
    numeric = df.select_dtypes("number").columns
    assoc, n_tests = [], 0
    for c in df.columns[df.isna().any()]:
        gone = df[c].isna()
        for o in numeric:
            a, b = df.loc[gone, o].dropna(), df.loc[~gone, o].dropna()
            if o == c or len(a) < 5 or len(b) < 5 or a.nunique() + b.nunique() < 3:
                continue
            n_tests += 1
            p = st.mannwhitneyu(a, b).pvalue
            assoc.append({"missing_in": c, "related_to": o, "median_when_missing": a.median(), "median_when_present": b.median(), "p": p})
    for a in assoc:
        a["p_bonferroni"] = min(1.0, a["p"] * n_tests)
    linked = [a for a in assoc if a["p_bonferroni"] < .05]
    return clean({
        "columns": {c: {"missing": int(n), "pct": round(100 * n / len(df), 2)} for c, n in df.isna().sum().items() if n},
        "rows_complete": int(df.notna().all(axis=1).sum()), "rows": len(df),
        "patterns": [{"missing_columns": [c for c, f in zip(df.columns, k) if f == "1"], "rows": int(n)} for k, n in patterns.head(15).items()],
        "associations": sorted(assoc, key=lambda x: x["p"])[:20], "linked": linked,
        "interpretation": ("Missingness is related to recorded variables, so complete-case analysis may be biased. Consider multiple imputation including those variables."
                           if linked else "No clear link with recorded variables was found. This does not establish that data are missing completely at random; "
                                          "missingness that depends on the missing value itself cannot be tested from the data."),
        "provenance": provenance(path, df)})


OPS = ("drop_duplicates", "trim_text", "recode_missing", "to_numeric", "rename", "drop_columns", "drop_rows_missing", "map_values", "exclude_rows")


def clean_data(path, operations: list[dict], out, sheet=None) -> dict:
    """Apply explicit, logged cleaning steps and write a new file. Never overwrites the input."""
    pd = need("pandas")
    src, dst = check_path(path), check_path(out, must_exist=False)
    if src == dst:
        raise PhdriError("would_overwrite", "The output file is the original dataset.", "Choose a new file name; keep raw data unchanged.")
    if dst.suffix.lower() not in (".csv", ".xlsx"):
        raise PhdriError("bad_format", "Cleaned data must be .csv or .xlsx.")
    df, log = load_data(src, sheet), []

    def cols(op):
        names = op.get("columns") or list(df.columns)
        bad = [c for c in names if c not in df.columns]
        if bad:
            raise PhdriError("unknown_column", f"No such column(s): {bad}", f"Columns: {list(df.columns)}")
        return names

    for op in operations:
        kind, rows, na = op.get("op"), len(df), int(df.isna().sum().sum())
        if kind not in OPS:
            raise PhdriError("invalid_input", f"Unknown cleaning step '{kind}'.", f"Use one of: {', '.join(OPS)}")
        try:
            if kind == "drop_duplicates":
                df = df.drop_duplicates()
            elif kind == "trim_text":
                for c in cols(op):
                    if not pd.api.types.is_numeric_dtype(df[c]):
                        df[c] = df[c].map(lambda x: x.strip() if isinstance(x, str) else x)
            elif kind == "recode_missing":
                for c in cols(op):
                    df[c] = df[c].mask(df[c].isin(op["values"]))
            elif kind == "to_numeric":
                for c in cols(op):
                    df[c] = pd.to_numeric(df[c], errors="coerce")
            elif kind == "rename":
                df = df.rename(columns=op["map"])
            elif kind == "drop_columns":
                df = df.drop(columns=cols(op))
            elif kind == "drop_rows_missing":
                df = df.dropna(subset=cols(op))
            elif kind == "map_values":
                df[op["column"]] = df[op["column"]].map(lambda x: op["map"].get(str(x), x))
            elif kind == "exclude_rows":
                if not op.get("reason"):
                    raise PhdriError("reason_required", "Excluding rows needs a reason.", "Give the pre-specified criterion in 'reason'.")
                df = df[~df[op["column"]].isin(op["values"])]
        except KeyError as exc:
            raise PhdriError("invalid_input", f"Step '{kind}' is missing {exc}.") from exc
        log.append({**op, "rows_before": rows, "rows_after": len(df), "new_missing_values": int(df.isna().sum().sum()) - na})
    dst.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dst, index=False) if dst.suffix.lower() == ".csv" else df.to_excel(dst, index=False)
    return clean({"output": str(dst), "log": log, "rows": len(df), "source": provenance(src, load_data(src, sheet)), "output_sha256": sha256(dst),
                  "note": "Report every exclusion and recode in the methods section."})
