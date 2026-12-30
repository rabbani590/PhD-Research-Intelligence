"""Research data management: dictionaries, quality, metadata, FAIR, plans, re-identification risk and the release decision.

Raw files are never changed, and nothing is uploaded.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .common import PhdriError, check_path, clean, need, now, read_json, sha256, validate, write_atomic, write_table
from .datasets import _PII, load_data, profile, provenance
from .sources import day, today as _today
from .writer import blank, fill, table, write

_TYPE = {"numeric": "number", "ordinal_or_count": "integer", "binary": "category", "categorical": "category", "text": "text", "identifier": "identifier", "identifier_or_text": "identifier", "datetime": "date", "empty": "empty"}
# Formats that stay readable without one company's program.
OPEN_FORMATS = {".csv", ".tsv", ".txt", ".json", ".jsonl", ".xml", ".parquet", ".geojson", ".gpkg", ".tif", ".tiff", ".nc", ".h5", ".hdf5", ".md", ".pdf", ".png", ".flac", ".sql", ".sqlite"}
OPEN_LICENCE = re.compile(r"^(?:cc0|cc[- ]?by|odc|odbl|pddl|public domain|mit|apache|bsd|gpl|open government)", re.I)
RULES = "Data protection law, the funder's terms and the institution's policy decide. Check them with the data protection office and the research office."


# ---- dictionary and quality

def dictionary(path, out=None, sheet=None) -> dict:
    """Draft a dictionary from the data. Meanings and units are left for the researcher."""
    p = profile(path, sheet=sheet)
    flagged = {f["column"] for f in p["privacy_flags"]}
    rows = [{"name": c["column"], "label": None, "type": _TYPE[c["kind"]] if c["kind"] != "binary" or c.get("levels") else "integer", "unit": None, "minimum": c.get("min") if c["column"] not in flagged else None, "maximum": c.get("max") if c["column"] not in flagged else None,
             "levels": {k: None for k in c["levels"]} if c.get("levels") and c["column"] not in flagged else None, "missing_codes": c.get("possible_missing_codes", []), "required": c["missing"] == 0, "unique": c["kind"].startswith("identifier"), "source": None, "personal": c["column"] in flagged} for c in p["columns"]]
    d = {"dataset": Path(path).name, "variables": rows}
    todo = [f"{r['name']}: meaning" for r in rows] + [f"{r['name']}: unit" for r in rows if r["type"] in ("number", "integer")] + [f"{r['name']}: meaning of each value" for r in rows if r["levels"]]
    r = {**d, "to_complete": todo, "note": "Types and ranges are what this file shows, not what is allowed. Correct the ranges before you use them as rules. Names and values of flagged columns are not copied."}
    if out:
        dst = check_path(out, must_exist=False)
        if dst.exists():
            raise PhdriError("would_overwrite", f"'{dst.name}' already exists.", "A completed dictionary must not be replaced. Choose a new name.")
        if dst.suffix.lower() == ".json":
            write_atomic(dst, json.dumps(clean(d), indent=2, ensure_ascii=False))
        else:
            write_table([{**x, "levels": "; ".join(f"{k} = {v or '?'}" for k, v in x["levels"].items()) if x["levels"] else None} for x in rows], dst)
        r["file"] = str(dst)
    return clean(r)


def quality(path, rules=None, sheet=None, today=None) -> dict:
    """Compare a dataset with its dictionary: completeness, validity, uniqueness and consistency, each with the rows concerned."""
    pd = need("pandas")
    df, issues = load_data(path, sheet), []
    say = lambda dim, col, text, bad=None: issues.append({"dimension": dim, "column": col, "problem": text, **({"rows": int(len(bad)), "first_rows": [int(i) + 2 for i in bad[:10]]} if bad is not None else {})})
    d = validate(read_json(rules) if not isinstance(rules, dict) else rules, "data-dictionary") if rules else None
    wide = df.isna().mean()
    if d:
        names = [v["name"] for v in d["variables"]]
        for c in [n for n in names if n not in df.columns]:
            say("completeness", c, "The dictionary names this column, but the data do not have it.")
        for c in [c for c in df.columns if c not in names]:
            say("documentation", c, "The column is not in the dictionary.")
        for v in d["variables"]:
            c = v["name"]
            if c not in df.columns:
                continue
            if not v.get("label"):
                say("documentation", c, "The meaning is not described.")
            s = df[c].mask(df[c].isin(v.get("missing_codes") or []))
            if v.get("required") and s.isna().any():
                say("completeness", c, "Required values are missing.", df.index[s.isna()])
            have = s.dropna()
            if v["type"] in ("number", "integer"):
                num = pd.to_numeric(have, errors="coerce")
                if num.isna().any():
                    say("validity", c, "Not a number.", have.index[num.isna()])
                num = num.dropna()
                if v["type"] == "integer" and (num % 1 != 0).any():
                    say("validity", c, "Not a whole number.", num.index[num % 1 != 0])
                for k, bad in (("minimum", lambda lim: num < lim), ("maximum", lambda lim: num > lim)):
                    if v.get(k) is not None and bad(v[k]).any():
                        say("validity", c, f"{'Below' if k == 'minimum' else 'Above'} the {k} of {v[k]}.", num.index[bad(v[k])])
            if v["type"] == "date":
                t = pd.to_datetime(have, errors="coerce", format="mixed") if len(have) else have
                if len(have) and t.isna().any():
                    say("validity", c, "Not a date.", have.index[t.isna()])
                if len(have) and (t.dropna() > pd.Timestamp(_today(today))).any():
                    say("validity", c, "The date is in the future.", t.dropna().index[t.dropna() > pd.Timestamp(_today(today))])
            if v.get("levels"):
                key = lambda x: str(int(x)) if isinstance(x, float) and x == int(x) else str(x)
                bad = have[~have.map(key).isin([str(k) for k in v["levels"]]) & ~have.astype(str).isin([str(k) for k in v["levels"]])]
                if len(bad):
                    say("validity", c, "Values that the dictionary does not list.", bad.index)
            if v.get("unique") and have.duplicated(keep=False).any():
                say("uniqueness", c, "Repeated values in a column that should be unique.", have.index[have.duplicated(keep=False)])
    if df.duplicated().any():
        say("uniqueness", None, "Fully repeated rows.", df.index[df.duplicated()])
    for c in df.columns:
        if df[c].isna().all():
            say("completeness", c, "The column is empty.")
    for a, b in ((a, b) for a in df.columns for b in df.columns if re.search(r"start|from|begin|admission|birth", a, re.I) and re.sub(r"start|from|begin|admission|birth", "", a.lower()) == re.sub(r"end|to$|stop|discharge|death", "", b.lower()) and a != b):
        ta, tb = (pd.to_datetime(df[x], errors="coerce", format="mixed") if not pd.api.types.is_numeric_dtype(df[x]) else df[x] for x in (a, b))
        if ta.dtype.kind == tb.dtype.kind and (tb < ta).any():
            say("consistency", b, f"Ends before '{a}'.", df.index[tb < ta])
    notes = profile(df=df)["notes"]
    dims = ("documentation", "completeness", "validity", "uniqueness", "consistency")
    return clean({"rows": len(df), "columns": len(df.columns), "cells_filled": round(1 - float(wide.mean()), 4), "issues": issues, "by_dimension": {k: sum(i["dimension"] == k for i in issues) for k in dims}, "checked_against_dictionary": bool(d), "other_notes": notes, "provenance": provenance(path, df),
                  "note": "Row numbers count from the top of the file, with the header as row 1. Whether a value is true cannot be seen from the file. " + ("" if d else "Without a dictionary, only empty columns, repeated rows and dates in the wrong order are found.")})


# ---- people in the data

def risk(path, quasi: list[str], sensitive=None, k=5, sheet=None) -> dict:
    """How many people share each combination of traits that others could know (k-anonymity), and how varied the sensitive value is within it (l-diversity)."""
    df = load_data(path, sheet)
    bad = [c for c in [*quasi, *([sensitive] if sensitive else [])] if c not in df.columns]
    if bad or not quasi:
        raise PhdriError("unknown_column", f"No such column(s): {bad}" if bad else "Name at least one trait that others could know.", f"Columns: {list(df.columns)}")
    if sensitive in quasi:
        raise PhdriError("invalid_input", "The sensitive column cannot also be a known trait.")
    g = df.astype({c: "string" for c in quasi}).fillna({c: "(missing)" for c in quasi}).groupby(quasi, dropna=False)
    size = g.size()
    direct = [c for c in df.columns if any(re.search(rx, c.replace("_", " ") if n != "name" else c, re.I) for n, rx in _PII.items() if n not in ("location",))]
    alone = {c: int((df[c].astype("string").fillna("(missing)").map(df[c].astype("string").fillna("(missing)").value_counts()) < k).sum()) for c in quasi}
    r = {"rows": len(df), "known_traits": quasi, "groups": int(len(size)), "k": int(size.min()), "rows_unique": int((size == 1).sum()), "rows_below_threshold": int(size[size < k].sum()), "threshold": k, "average_risk": float(len(size) / len(df)), "highest_risk": float(1 / size.min()),
         "rows_in_small_groups_by_trait": alone, "direct_identifiers": direct}
    if sensitive:
        l = g[sensitive].nunique(dropna=False)
        r |= {"sensitive": sensitive, "l": int(l.min()), "groups_with_one_sensitive_value": int(((l == 1) & (size > 1)).sum())}
    r["meets_threshold"] = r["k"] >= k and not direct
    return clean({**r, "provenance": provenance(path, df), "note": "This measures risk inside the file for the traits you named. It does not know what others can link to it, so it cannot show that data are anonymous. Text, images, places and rare events need reading by a person. " + RULES})


STEPS = ("drop", "code", "band", "year", "topcode", "bottomcode", "group", "round")


def deidentify(path, spec: list[dict], out, key=None, sheet=None) -> dict:
    """Write a changed copy: drop, code, band, year, topcode, bottomcode, group or round. Codes use a secret key kept in its own file."""
    import hashlib
    import hmac
    import secrets

    pd = need("pandas")
    src, dst = check_path(path), check_path(out, must_exist=False)
    if dst.exists():
        raise PhdriError("would_overwrite", f"'{dst.name}' already exists.", "Choose a new file name.")
    if dst.suffix.lower() not in (".csv", ".xlsx"):
        raise PhdriError("bad_format", "The copy is written as .csv or .xlsx.")
    if not spec or not isinstance(spec, list):
        raise PhdriError("invalid_input", "Give a list of steps.", "Steps: " + ", ".join(STEPS))
    df, log, secret, kfile, made = load_data(src, sheet), [], None, None, False
    if any(s.get("do") == "code" for s in spec):
        if not key:
            raise PhdriError("key_required", "Coding needs a key file.", "Name a file for the key, outside the folder that you share.")
        kfile = check_path(key, must_exist=False)
        if kfile.parent == dst.parent:
            raise PhdriError("key_too_close", "The key would lie beside the shared copy.", "Keep the key in another folder with stricter access.")
        if kfile.exists():
            secret = bytes.fromhex(kfile.read_text().strip())
        else:
            secret, made = secrets.token_bytes(32), True
    for s in spec:
        c, do = s.get("column"), s.get("do")
        if c not in df.columns:
            raise PhdriError("unknown_column", f"No such column: {c}", f"Columns: {list(df.columns)}")
        if do not in STEPS:
            raise PhdriError("invalid_input", f"Unknown step '{do}'.", "Use: " + ", ".join(STEPS))
        before = int(df[c].nunique())
        try:
            num = pd.to_numeric(df[c], errors="coerce") if do in ("band", "topcode", "bottomcode", "round") else None
            if num is not None and num.isna().sum() > df[c].isna().sum():
                raise PhdriError("invalid_input", f"'{c}' is not numeric, so '{do}' does not fit.")
            if do == "drop":
                df = df.drop(columns=c)
            elif do == "code":
                df[c] = df[c].map(lambda v: v if pd.isna(v) else "P" + hmac.new(secret, str(v).strip().encode(), hashlib.sha256).hexdigest()[:12])
            elif do == "band":
                w = s["width"]
                low = (num // w * w)
                df[c] = [None if pd.isna(v) else f"{v:g} to <{v + w:g}" for v in low]
            elif do == "year":
                t = pd.to_datetime(df[c], errors="coerce", format="mixed")
                if t.isna().sum() > df[c].isna().sum():
                    raise PhdriError("invalid_input", f"'{c}' holds values that are not dates.")
                df[c] = t.dt.year.astype("Int64")
            elif do == "topcode":
                df[c] = [None if pd.isna(v) else f"{s['at']} or more" if v >= s["at"] else f"{v:g}" for v in num]
            elif do == "bottomcode":
                df[c] = [None if pd.isna(v) else f"{s['at']} or less" if v <= s["at"] else f"{v:g}" for v in num]
            elif do == "group":
                df[c] = df[c].map(lambda v: v if pd.isna(v) else s["map"].get(str(v), s.get("other", "Other")))
            elif do == "round":
                df[c] = (num / s["to"]).round() * s["to"]
        except KeyError as exc:
            raise PhdriError("invalid_input", f"The step '{do}' for '{c}' needs {exc}.") from exc
        log.append({"column": c, "do": do, "values_before": before, "values_after": 0 if do == "drop" else int(df[c].nunique())})
    if made:
        import os

        kfile.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(kfile, secret.hex())
        os.chmod(kfile, 0o600)
    dst.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dst, index=False) if dst.suffix.lower() == ".csv" else df.to_excel(dst, index=False)
    left = [f["column"] for f in profile(df=df)["privacy_flags"] if not any(l["column"] == f["column"] for l in log)]
    return clean({"file": str(dst), "sha256": sha256(dst), "source_sha256": sha256(src), "steps": log, "key_file": str(kfile) if kfile else None, "still_flagged": left,
                  "note": "Coded data with a key somewhere are pseudonymised, and in many laws still personal data. Run data risk on the copy. The original was not changed."})


# ---- metadata, FAIR, release

_MUST = {"identifier": "Identifier (DOI)", "creators": "Creators", "title": "Title", "publisher": "Publisher", "publication_year": "Publication year", "resource_type": "Resource type"}
_SHOULD = {"description": "Description", "keywords": "Subjects", "licence": "Licence", "language": "Language", "version": "Version", "related": "Related works", "funder": "Funder", "collected_from": "Period of collection", "method": "Method", "dictionary": "Data dictionary"}


def load_record(path) -> dict:
    return validate(read_json(path), "dataset-metadata")


def metadata(rec: dict, out=None) -> dict:
    """Check a dataset record against the properties that DataCite requires, and write a README."""
    validate(rec, "dataset-metadata")
    bad = [f"ORCID {c['orcid']} of {c['name']} fails its check digit." for c in rec.get("creators", []) if c.get("orcid") and not valid_orcid(c["orcid"])]
    from .citations import normalise_doi

    if rec.get("identifier") and re.match(r"(?:https?://(?:dx\.)?doi\.org/|doi:|10\.)", rec["identifier"], re.I) and not normalise_doi(rec["identifier"]):
        bad.append("The identifier looks like a DOI but is not a valid one.")
    a, b = day(rec.get("collected_from"), "collected_from") if re.fullmatch(r"\d{4}-\d\d-\d\d", rec.get("collected_from") or "") else None, day(rec.get("collected_to"), "collected_to") if re.fullmatch(r"\d{4}-\d\d-\d\d", rec.get("collected_to") or "") else None
    if a and b and b < a:
        bad.append("Collection ends before it starts.")
    r = {"title": rec["title"], "required_missing": [v for k, v in _MUST.items() if not rec.get(k)], "recommended_missing": [v for k, v in _SHOULD.items() if not rec.get(k)], "problems": bad}
    r["complete"] = not r["required_missing"] and not bad
    if out:
        who = "; ".join(c["name"] + (f" ({c['orcid']})" if c.get("orcid") else "") for c in rec.get("creators", []))
        L = [f"# {rec['title']}", "", fill(rec.get("description"), "what the data are and why they were collected"), ""]
        L += table([{"k": k, "v": v} for k, v in (("Creators", fill(who, "creators")), ("Identifier", fill(rec.get("identifier"), "issued by the repository")), ("Publisher", fill(rec.get("publisher"), "repository")), ("Year", fill(rec.get("publication_year"), "year")), ("Version", fill(rec.get("version"), "version")), ("Licence", fill(rec.get("licence"), "licence")),
                    ("Collected", " to ".join(filter(None, [rec.get("collected_from"), rec.get("collected_to")])) or blank("period")), ("Place", fill(rec.get("place"), "place")), ("Access", fill(rec.get("access"), "access level") + (f". {rec['access_conditions']}" if rec.get("access_conditions") else "")))], {"k": "Item", "v": "Value"})
        L += ["## Method", "", fill(rec.get("method"), "how the data were collected and processed"), "", "## Files", "", *(table(rec["files"], ["file", "description"]) if rec.get("files") else [blank("files and what each holds"), ""]), "## Variables", "", f"See {fill(rec.get('dictionary'), 'data dictionary')}.", ""]
        r |= {k: v for k, v in write(L, out).items() if k != "sha256"}
    return clean(r)


def valid_orcid(v: str) -> bool:
    d = re.sub(r"^https?://orcid\.org/|-", "", v.strip())
    if not re.fullmatch(r"\d{15}[\dXx]", d):
        return False
    t = 0
    for c in d[:15]:
        t = (t + int(c)) * 2
    c = (12 - t % 11) % 11
    return d[15].upper() == ("X" if c == 10 else str(c))


def fair(rec: dict) -> dict:
    """The fifteen FAIR principles, answered only where the record shows it."""
    validate(rec, "dataset-metadata")
    pid = bool(re.match(r"(?:https?://)?(?:dx\.)?(?:doi\.org/)?(?:doi:)?10\.\d{4,9}/|hdl:|ark:|https?://hdl\.", rec.get("identifier") or "", re.I))
    exts = {Path(f["file"]).suffix.lower() for f in rec.get("files", [])}
    rich = [k for k in ("description", "keywords", "method", "creators", "collected_from") if rec.get(k)]
    repo = bool(rec.get("repository"))
    yes, ask = "shown", "ask_repository"
    T = [("F1", "Data and metadata have a persistent identifier", yes if pid else "missing", "A DOI or handle, issued by a repository"), ("F2", "Rich metadata", yes if len(rich) == 5 else "partial" if len(rich) > 2 else "missing", "Description, keywords, method, creators, period"),
         ("F3", "Metadata name the data's identifier", yes if pid else "missing", "The identifier in the record"), ("F4", "Registered in a searchable resource", ask if repo else "missing", "Does the repository send metadata to a search index?"),
         ("A1", "Retrievable by identifier with a standard protocol", ask if pid and repo else "missing", "Does the DOI open over https?"), ("A1.1", "The protocol is open and free", ask if repo else "missing", "https is"), ("A1.2", "Authentication where needed", (yes if rec.get("access") == "open" else yes if rec.get("access_conditions") else "missing") if rec.get("access") else "missing", "State who may apply and how"),
         ("A2", "Metadata stay when data go", ask if repo else "missing", "Does the repository keep a landing page?"), ("I1", "A formal, shared format", yes if exts and exts <= OPEN_FORMATS else "partial" if exts & OPEN_FORMATS else "missing", "Open file formats: " + (", ".join(sorted(exts - OPEN_FORMATS)) + " is tied to one program" if exts - OPEN_FORMATS else "none recorded" if not exts else "all")),
         ("I2", "FAIR vocabularies", yes if rec.get("vocabulary") else "missing", "Name the vocabulary or ontology"), ("I3", "Qualified links to other data and papers", yes if rec.get("related") else "missing", "Fill 'related'"),
         ("R1", "Many accurate attributes", yes if rec.get("dictionary") and len(rich) == 5 else "partial" if rec.get("dictionary") or len(rich) > 2 else "missing", "A data dictionary and full description"), ("R1.1", "Clear licence", yes if rec.get("licence") else "missing", "Choose a licence"),
         ("R1.2", "Detailed provenance", yes if rec.get("method") and rec.get("version") else "partial" if rec.get("method") else "missing", "Method and version"), ("R1.3", "Community standards", yes if rec.get("vocabulary") and rec.get("dictionary") else "missing", "The field's own metadata standard")]
    rows = [{"principle": a, "asks": b, "state": c, "to_do": d if c != yes else None} for a, b, c, d in T]
    return {"title": rec["title"], "principles": rows, "counts": {s: sum(r["state"] == s for r in rows) for s in (yes, "partial", "missing", ask)}, "note": "This reads the record, not the repository. It is a working list and not a FAIR certificate. FAIR does not mean open: restricted data can be FAIR."}


def release(rec: dict, folder=None, base=None, today=None) -> dict:
    """The data governance decision: what stands in the way of sharing this dataset. It never uploads anything."""
    validate(rec, "dataset-metadata")
    stop, warn = [], []
    get = rec.get
    if not get("classification"):
        stop.append("The data have no classification.")
    elif get("classification") == "restricted" and get("access") != "metadata_only":
        stop.append("Restricted data are not shared. Publish the metadata only.")
    elif get("classification") == "confidential" and get("access") == "open":
        stop.append("Confidential data cannot be open. Use restricted access.")
    if get("personal_data") in (None, "unknown"):
        stop.append("Nobody has recorded whether these are personal data.")
    if get("personal_data") is True and get("access") != "metadata_only":
        if get("consent_allows_sharing") is not True:
            stop.append("Consent to sharing is not confirmed.")
        if get("identifiers_removed") is not True and get("access") == "open":
            stop.append("Identifiers are still in the data.")
        warn.append("Run data risk on the file to be shared and have a person read free text.")
    if get("third_party_material") in (None, "unknown"):
        warn.append("Record whether the data hold material of others.")
    if get("third_party_material") is True and get("third_party_permission") is not True:
        stop.append("Permission for the third-party material is missing.")
    if not get("licence"):
        stop.append("No licence is chosen.")
    elif get("access") == "restricted" and OPEN_LICENCE.match(get("licence")):
        warn.append("An open licence does not fit restricted access. Use a data use agreement.")
    if not get("access"):
        stop.append("The access level is not chosen.")
    if get("access") in ("restricted", "embargoed") and not get("access_conditions"):
        stop.append("The conditions of access are not written down.")
    if not get("release_agreed_by"):
        stop.append("No named person has agreed to the release.")
    if not get("repository"):
        warn.append("No repository is named.")
    end = day(get("retention_until"), "retention_until")
    if end and end < _today(today):
        stop.append(f"The retention period ended on {end}. Decide on deletion before anything else.")
    elif not end:
        warn.append("No end of retention is recorded.")
    seen, base = [], Path(base or ".")
    for f in rec.get("files", []):
        p = check_path(base / f["file"], must_exist=False)
        if not p.is_file():
            warn.append(f"'{f['file']}' was not found, so its content was not looked at.")
            continue
        flags = []
        if p.suffix.lower() in (".csv", ".tsv", ".xlsx", ".json", ".jsonl", ".xml", ".parquet", ".db", ".sqlite", ".sql"):
            try:
                flags = [x["column"] for x in profile(p)["privacy_flags"]]
            except PhdriError as exc:
                warn.append(f"'{f['file']}' could not be read: {exc.message}")
        else:
            warn.append(f"'{f['file']}' is not a table. A person must look for personal data in it.")
        if flags and get("access") != "metadata_only":
            stop.append(f"'{f['file']}' has columns that look like personal data: {', '.join(flags)}.")
        seen.append({"file": f["file"], "sha256": sha256(p), "flagged_columns": flags})
    if folder and get("personal_data") is True:
        from . import ethics

        e = ethics.status(folder, today)
        if not e["may_collect_data"]:
            stop.append(f"Ethics record: {e['state'].replace('_', ' ')}.")
    if folder and (Path(folder) / ".phd-research" / "repro.json").exists():
        from . import repro

        known = {d["sha256"] for d in repro._load(folder)["datasets"]}
        warn += [f"'{f['file']}' is not a dataset version in the reproducibility record. Check that it is the version behind the results." for f in seen if f["sha256"] not in known]
    return clean({"title": rec["title"], "may_be_shared": not stop, "blocked_by": stop, "also_check": warn, "files": seen, "checked_at": now(), "note": "The record decides, and a person must confirm it. Nothing was sent anywhere. " + RULES})


# ---- plan

_PLAN = [  # headings follow the six core requirements of Science Europe
    ("1. Data description and reuse", [("reused_data", "existing data that are reused, or why none fit")]),
    ("2. Documentation and quality", [("metadata_standard", "metadata standard of the field"), ("naming", "folder and file naming"), ("versioning", "how versions are kept apart"), ("quality_control", "checks during collection and entry")]),
    ("3. Storage and backup during research", [("storage", "where the data are kept"), ("backup", "how often, where, and who tests recovery"), ("security", "access control and encryption")]),
    ("4. Legal and ethical requirements", [("legal_basis", "legal basis for personal data, or why there are none"), ("pseudonymisation", "when and how identifiers are removed, and where the key is"), ("ethics", "ethics review and its reference"), ("ownership", "who owns the data and any third-party rights")]),
    ("5. Sharing and long-term preservation", [("sharing", "what is shared, with whom and when; what is not, and why"), ("repository", "repository"), ("identifiers", "persistent identifier"), ("licence", "licence"), ("embargo", "embargo, or none"), ("selection", "what is kept and what is deleted"), ("retention", "how long, and which rule sets it")]),
    ("6. Responsibilities and resources", [("responsible", "named person during and after the project"), ("costs", "staff time, storage and repository costs")]),
]


def plan(spec: dict, out) -> dict:
    """Write a data management plan. Missing answers become marked gaps and a list."""
    validate(spec, "dmp")
    L = [f"# Data management plan: {spec['title']}", "", *table([{"k": k, "v": fill(spec.get(f), k.lower())} for k, f in (("Researcher", "researcher"), ("Institution", "institution"), ("Funder", "funder"), ("Version", "version"), ("Date", "date"))], {"k": "Item", "v": "Value"})]
    odd = []
    for head, fields in _PLAN:
        L += [f"## {head}", ""]
        if head[0] == "1":
            L += table(spec["datasets"], ["name", "kind", "format", "volume", "source", "classification"]) if spec.get("datasets") else [blank("each dataset with its kind, format, size and source"), ""]
        for f, what in fields:
            if f in ("legal_basis", "pseudonymisation") and spec.get("personal_data") is False:
                L += [f"**{f.replace('_', ' ').capitalize()}:** {spec.get(f) or 'Not needed: the project holds no personal data.'}", ""]
            else:
                L += [f"**{f.replace('_', ' ').capitalize()}:** {fill(spec.get(f), what)}", ""]
    for d in spec.get("datasets", []):
        if not d.get("classification"):
            odd.append(f"'{d['name']}' has no classification.")
        if d.get("format") and "." + d["format"].lower().strip(". ") not in OPEN_FORMATS and re.fullmatch(r"\.?\w{2,5}", d["format"]):
            odd.append(f"'{d['name']}': {d['format']} may need one program. Name an open format for the archive copy.")
    if spec.get("personal_data") in (None, "unknown"):
        odd.append("Say whether the project holds personal data.")
    if spec.get("personal_data") is True and re.search(r"\b(open(?:ly)?|public(?:ly)?)\b", spec.get("sharing") or "", re.I) and not spec.get("pseudonymisation"):
        odd.append("Personal data are to be shared openly, but the plan does not say how identifiers are removed.")
    w = write(L, out)
    return {**w, "to_check": odd, "complete": not w["to_complete"] and not odd, "note": "The headings follow common funder requirements. Use the funder's own template where it has one. " + RULES}
