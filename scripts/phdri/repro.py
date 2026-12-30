"""Reproducibility records: dataset versions, environments, executed scripts, re-run checks and provenance.

Nothing here calls a result reproducible because files are tidy. Only a repeated run with matching outputs counts.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .common import PhdriError, check_path, child_env, clean, now, read_json, sha256, validate, write_atomic

SNAPSHOT_MB = 100
_SECRET = re.compile(r"(?i)(api[-_]?key|token|secret|passw(?:or)?d)")


def _base(folder) -> Path:
    d = check_path(folder)
    if not d.is_dir():
        raise PhdriError("not_a_folder", f"'{d}' is not a folder.")
    return d


def _load(folder, must=True) -> dict:
    p = check_path(_base(folder) / ".phd-research" / "repro.json", must_exist=False)
    if p.exists():
        return validate(read_json(p), "repro")
    if must:
        raise PhdriError("no_record", f"No reproducibility record in '{folder}'.", "Start one with repro dataset, repro env or repro run.")
    return {"schema_version": 1, "created": now(), "next_id": 1, "datasets": [], "environments": [], "runs": [], "log": []}


def _save(folder, st):
    base = _base(folder) / ".phd-research"
    validate(clean(st), "repro")
    write_atomic(base / "repro.json", json.dumps(clean(st), indent=2, ensure_ascii=False))
    if not (base / ".gitignore").exists():
        write_atomic(base / ".gitignore", "*\n")


def _id(st, letter):
    st["next_id"] += 1
    return f"{letter}{st['next_id'] - 1}"


def _rel(folder, p: Path) -> str:
    b = _base(folder)
    return p.relative_to(b).as_posix() if b in p.parents else p.as_posix()


def _full(folder, name) -> Path:
    p = Path(name).expanduser()
    return check_path(p if p.is_absolute() else _base(folder) / p, must_exist=False)


def _file(folder, name, must=True) -> dict:
    p = _full(folder, name)
    if not p.is_file():
        if must:
            raise PhdriError("file_not_found", f"No file at '{p}'.", "Paths are read from the project folder.")
        return {"path": _rel(folder, p), "sha256": None, "bytes": None}
    return {"path": _rel(folder, p), "sha256": sha256(p), "bytes": p.stat().st_size}


def _get(st, kind, i):
    x = next((x for x in st[kind] if x["id"] == i), None)
    if x is None:
        raise PhdriError("not_found", f"No '{i}' in the record.", f"Known: {', '.join(x['id'] for x in st[kind]) or 'none'}")
    return x


# ---------- datasets ----------

def add_dataset(folder, file, name=None, note=None, parent=None, snapshot=False) -> dict:
    from .datasets import load_data

    st, f = _load(folder, False), _file(folder, file)
    if parent:
        _get(st, "datasets", parent)
    same = next((d for d in st["datasets"] if d["sha256"] == f["sha256"]), None)
    if same:
        return {"dataset": same, "new": False, "note": "This exact content is already registered."}
    src = _full(folder, file)
    df = load_data(src)
    d = {"id": _id(st, "D"), "name": name or src.name, "path": f["path"], "sha256": f["sha256"], "bytes": f["bytes"], "rows": len(df), "columns": list(df.columns), "parent": parent, "note": note, "snapshot": None, "at": now()}
    if snapshot:
        if f["bytes"] > SNAPSHOT_MB * 1024 ** 2:
            raise PhdriError("too_large", f"The file is larger than the {SNAPSHOT_MB} MB snapshot limit.", "Register it without a snapshot and keep the versions in your own archive.")
        dst = _base(folder) / ".phd-research" / "snapshots" / (d["sha256"][:16] + src.suffix.lower())
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        d["snapshot"] = _rel(folder, dst)
    st["datasets"].append(d)
    _save(folder, st)
    return {"dataset": d, "new": True, "note": "A snapshot is a second copy of the data. Delete it with the original when the ethics approval says so." if snapshot else
            "Only the hash was stored. Without a snapshot, an overwritten version cannot be compared later."}


def _content(folder, d) -> Path:
    for n in (d["path"], d.get("snapshot")):
        p = _full(folder, n) if n else None
        if p and p.is_file() and sha256(p) == d["sha256"]:
            return p
    raise PhdriError("version_lost", f"The content of {d['id']} is no longer available.", "Its file changed or moved and there is no snapshot. Register later versions with --snapshot.")


def diff(folder, a, b, key=None, show_values=False) -> dict:
    """Compare two registered versions. Values are hidden unless asked for, since rows may describe people."""
    from .datasets import load_data

    st = _load(folder)
    x, y = (load_data(_content(folder, _get(st, "datasets", i))) for i in (a, b))
    out = {"from": a, "to": b, "rows": [len(x), len(y)], "columns_added": [c for c in y if c not in x], "columns_removed": [c for c in x if c not in y]}
    both = [c for c in x if c in y]
    out["types_changed"] = {c: [str(x[c].dtype), str(y[c].dtype)] for c in both if x[c].dtype != y[c].dtype}
    if not key:
        out["note"] = "Without a key column rows cannot be matched. Give --key with the column that identifies a row."
        return out
    if key not in both:
        raise PhdriError("unknown_column", f"'{key}' is not in both versions.", f"Shared columns: {both}")
    for n, d in ((a, x), (b, y)):
        if d[key].isna().any() or d[key].astype(str).duplicated().any():
            raise PhdriError("bad_key", f"'{key}' is missing or repeated in {n}, so rows cannot be matched.")
    x, y = x.set_index(x[key].astype(str)), y.set_index(y[key].astype(str))
    out |= {"rows_added": len(set(y.index) - set(x.index)), "rows_removed": len(set(x.index) - set(y.index))}
    ids, changed, rows = [i for i in x.index if i in set(y.index)], {}, set()
    cells = []
    for c in both:
        u, v = x.loc[ids, c], y.loc[ids, c]
        try:
            same = (u.astype(float) == v.astype(float)) | (u.isna() & v.isna())
        except (TypeError, ValueError):
            same = (u.astype(str) == v.astype(str)) & (u.isna() == v.isna())
        off = [i for i, s in zip(ids, same.tolist()) if not s]
        if off:
            changed[c] = len(off)
            rows |= set(off)
            cells += [{"row": i, "column": c, "from": u[i], "to": v[i]} for i in off]
    out |= {"rows_changed": len(rows), "cells_changed_by_column": changed}
    if show_values:
        out |= {"cells": cells[:200], "added_keys": sorted(set(y.index) - set(x.index))[:200], "removed_keys": sorted(set(x.index) - set(y.index))[:200]}
    out["note"] = "Record why each change was made. A comparison shows what changed, not whether it was right."
    return clean(out)


# ---------- environment ----------

def capture() -> dict:
    import importlib.metadata as md

    pk = {}
    for d in md.distributions():
        n = d.metadata["Name"] if d.metadata else None
        if n:
            pk.setdefault(n.lower().replace("_", "-"), d.version)
    e = {"python": platform.python_version(), "implementation": platform.python_implementation(), "platform": platform.platform(), "machine": platform.machine(), "packages": dict(sorted(pk.items())), "r": None}
    r = shutil.which("Rscript")
    if r:
        try:
            got = subprocess.run([r, "--vanilla", "-e", "cat(as.character(getRversion()), '\\n'); p <- installed.packages()[, 'Version']; cat(paste(names(p), p), sep = '\\n')"], capture_output=True, text=True, timeout=60)
            L = got.stdout.split("\n")
            if got.returncode == 0 and L[0].strip():
                e["r"] = {"version": L[0].strip(), "packages": dict(sorted(x.split() for x in L[1:] if len(x.split()) == 2))}
        except (OSError, subprocess.TimeoutExpired):
            pass
    return e


def _env_id(st, e=None) -> str:
    e = e or capture()
    for x in reversed(st["environments"]):
        if all(x.get(k) == v for k, v in e.items()):
            return x["id"]
    st["environments"].append({"id": _id(st, "E"), "at": now(), **e})
    return st["environments"][-1]["id"]


def _env_diff(a, b) -> dict:
    pa, pb = a["packages"], b["packages"]
    out = {k: [a.get(k), b.get(k)] for k in ("python", "platform", "machine") if a.get(k) != b.get(k)}
    out["packages_changed"] = {k: [pa[k], pb[k]] for k in pa if k in pb and pa[k] != pb[k]}
    out["packages_missing"], out["packages_new"] = sorted(set(pa) - set(pb)), sorted(set(pb) - set(pa))
    ra, rb = (a.get("r") or {}), (b.get("r") or {})
    if ra != rb:
        qa, qb = ra.get("packages") or {}, rb.get("packages") or {}
        out["r"] = {"version": [ra.get("version"), rb.get("version")], "packages_changed": {k: [qa.get(k), qb.get(k)] for k in sorted(set(qa) | set(qb)) if qa.get(k) != qb.get(k)}}
    out["same"] = not any(out.values())
    return out


def environment(folder, compare=None, lock=None) -> dict:
    st = _load(folder, False)
    e = capture()
    out = {}
    if compare:
        out["comparison"] = {"recorded": compare, **_env_diff(_get(st, "environments", compare), e)}
    i = _env_id(st, e)
    _save(folder, st)
    out |= {"environment": i, "python": e["python"], "platform": e["platform"], "packages": len(e["packages"]), "r": (e["r"] or {}).get("version")}
    if lock:
        dst = _full(folder, lock)
        if dst.exists():
            raise PhdriError("would_overwrite", f"'{dst.name}' already exists.", "Choose a new file name.")
        write_atomic(dst, f"# Python {e['python']} on {e['platform']}, recorded {now()}\n" + "".join(f"{k}=={v}\n" for k, v in e["packages"].items()))
        out["lock_file"] = str(dst)
    out["note"] = "Describes the Python that runs this tool. System libraries, drivers and hardware are not recorded in detail."
    return out


# ---------- runs ----------

def _git(folder) -> dict | None:
    exe = shutil.which("git")
    if not exe:
        return None
    go = lambda *a: subprocess.run([exe, "-C", str(_base(folder)), *a], capture_output=True, text=True, timeout=20)
    try:
        h = go("rev-parse", "HEAD")
        return {"commit": h.stdout.strip(), "uncommitted_changes": bool(go("status", "--porcelain").stdout.strip())} if h.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def _execute(folder, argv, seed, timeout) -> dict:
    exe = sys.executable if re.fullmatch(r"python(3(\.\d+)?)?(\.exe)?", argv[0]) else shutil.which(argv[0])
    if not exe:
        raise PhdriError("command_not_found", f"'{argv[0]}' was not found.", "Give a program on the PATH, such as python or Rscript.")
    env = child_env(keys=True)
    if seed is not None:
        env |= {"PHDRI_SEED": str(seed), "PYTHONHASHSEED": str(seed % 4294967296)}
    t = time.monotonic()
    try:  # a list of arguments and no shell: nothing in a file name can become a command
        r = subprocess.run([exe, *argv[1:]], cwd=_base(folder), env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
        code, out, err, state = r.returncode, r.stdout, r.stderr, "succeeded" if r.returncode == 0 else "failed"
    except subprocess.TimeoutExpired as exc:
        code, out, err, state = None, exc.stdout or b"", exc.stderr or b"", "timed_out"
    text = lambda b: b.decode("utf-8", "replace").replace("\r\n", "\n")
    return {"exit_code": code, "status": state, "seconds": round(time.monotonic() - t, 2), "elapsed": time.monotonic() - t, "stdout_sha256": hashlib.sha256(text(out).encode()).hexdigest(), "stdout": text(out)[-2000:], "stderr": text(err)[-2000:]}


def run(folder, argv, inputs=(), outputs=(), seed=None, timeout=3600, note=None) -> dict:
    """Run a script that the researcher named, and record what went in and what came out."""
    argv = [a for k, a in enumerate(argv) if not (k == 0 and a == "--")]
    if not argv:
        raise PhdriError("invalid_input", "Give the command after two dashes.", "Example: repro run . --output out.csv -- python analysis.py")
    if any(_SECRET.search(a) for a in argv):
        raise PhdriError("secret_in_command", "The command line seems to hold a password or key, and it would be stored.", "Pass secrets through environment variables.")
    st = _load(folder, False)
    ins = [_file(folder, f) for f in inputs]
    code = [_file(folder, a) for a in argv[1:] if re.search(r"\.(py|r|rmd|qmd|ipynb|jl|sh|do|sps|m)$", a, re.I) and _full(folder, a).is_file()]
    if {f["path"] for f in ins} & {_rel(folder, _full(folder, o)) for o in outputs}:
        raise PhdriError("invalid_input", "A file cannot be both an input and an output.", "Write results to a new file.")
    before = {o: _full(folder, o).stat().st_mtime_ns if _full(folder, o).exists() else None for o in outputs}
    res = _execute(folder, argv, seed, timeout)
    outs, warn = [], []
    for o in outputs:
        f = _file(folder, o, must=False)
        f["written"] = f["sha256"] is not None and _full(folder, o).stat().st_mtime_ns != before[o]
        if not f["written"]:
            warn.append(f"'{f['path']}' was not written by this run." if f["sha256"] else f"'{f['path']}' does not exist after the run.")
        outs.append(f)
    if any(_file(folder, f["path"], must=False)["sha256"] != f["sha256"] for f in ins):
        warn.append("An input file changed during the run.")
    if not code:
        warn.append("No script file was found in the command, so the code itself was not recorded.")
    for f in code:
        s = scan_seeds([_full(folder, f["path"])])["files"][0]
        if s["state"] in ("no seed", "a generator without a seed"):
            warn.append(f"'{f['path']}' uses random numbers and sets no seed.")
    git = _git(folder)
    if git and git["uncommitted_changes"]:
        warn.append("The git repository has uncommitted changes, so the commit alone does not identify the code.")
    r = {"id": _id(st, "R"), "at": now(), "argv": list(argv), "seed": seed, "note": note, "inputs": ins, "outputs": outs, "code": code, "git": git, "environment": _env_id(st),
         **{k: res[k] for k in ("exit_code", "status", "seconds", "stdout_sha256")}, "warnings": warn, "checks": []}
    st["runs"].append(r)
    _save(folder, st)
    return {**r, "stdout_end": res["stdout"], "stderr_end": res["stderr"], "next": "Recorded once. Use repro check to see whether a second run gives the same outputs. Printed output is shown here but only its hash is stored."}


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _close(a, b, tol):
    if a == b:
        return True
    x, y = _num(a), _num(b)
    if isinstance(a, bool) or isinstance(b, bool) or x is None or y is None:
        return False
    return (math.isnan(x) and math.isnan(y)) or math.isclose(x, y, rel_tol=tol, abs_tol=tol)


def _near(a: Path, b: Path, tol) -> tuple[bool, str]:
    """Compare two CSV or JSON files value by value."""
    ext = a.suffix.lower()
    try:
        if ext in (".csv", ".tsv"):
            u, v = (list(csv.reader(io.StringIO(p.read_text(encoding="utf-8-sig")), delimiter="\t" if ext == ".tsv" else ",")) for p in (a, b))
            if [len(r) for r in u] != [len(r) for r in v]:
                return False, "different number of rows or columns"
            off = sum(not _close(x, y, tol) for r, s in zip(u, v) for x, y in zip(r, s))
            return off == 0, f"{off} cell(s) differ by more than {tol}" if off else f"all values agree within {tol}"
        if ext == ".json":
            def same(x, y):
                if isinstance(x, dict) and isinstance(y, dict):
                    return x.keys() == y.keys() and all(same(x[k], y[k]) for k in x)
                if isinstance(x, list) and isinstance(y, list):
                    return len(x) == len(y) and all(map(same, x, y))
                return _close(x, y, tol) if type(x) in (int, float) and type(y) in (int, float) else x == y

            ok = same(*(json.loads(p.read_text(encoding="utf-8-sig")) for p in (a, b)))
            return ok, f"all values agree within {tol}" if ok else f"some values differ by more than {tol}"
    except (ValueError, OSError):
        return False, "the files could not be read for a value comparison"
    return False, "the bytes differ and this file type has no value comparison"


def check(folder, run_id, tolerance=0.0, timeout=3600) -> dict:
    """Repeat a recorded run and compare its outputs. The original outputs are put back afterwards."""
    st = _load(folder)
    r = _get(st, "runs", run_id)
    if r["status"] != "succeeded":
        raise PhdriError("invalid_state", f"{run_id} did not succeed, so there is nothing to compare.")
    want = [o for o in r["outputs"] if o["sha256"] and o.get("written")]
    if not want:
        raise PhdriError("no_outputs", f"{run_id} recorded no output file that it wrote.", "Name the result files with --output when you run the script.")
    moved = [f["path"] for f in r["inputs"] + r["code"] if _file(folder, f["path"], must=False)["sha256"] != f["sha256"]]
    if moved:
        raise PhdriError("inputs_changed", f"These files changed since {run_id}: {', '.join(moved)}", "Restore them, or record a new run. A repeat with other inputs tests nothing.")
    env = _env_diff(_get(st, "environments", r["environment"]), capture())
    keep = _base(folder) / ".phd-research" / "rerun" / r["id"]
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        old = {}
        for k, o in enumerate(r["outputs"]):
            p = _full(folder, o["path"])
            if p.is_file():
                old[o["path"]] = Path(tmp) / f"{k}{p.suffix}"
                shutil.move(str(p), old[o["path"]])  # moved away, so that a stale file can never pass
        try:
            res = _execute(folder, r["argv"], r["seed"], timeout)
            for o in want:
                p, row = _full(folder, o["path"]), {"file": o["path"]}
                b = old.get(o["path"])
                if not p.is_file():
                    row |= {"match": "missing", "detail": "the repeat did not write it"}
                elif sha256(p) == o["sha256"]:
                    row |= {"match": "identical"}
                else:
                    ok, why = _near(b, p, tolerance) if tolerance > 0 and b and sha256(b) == o["sha256"] else (False, "the bytes differ" + ("" if tolerance else "; give --tolerance to compare numbers")
                                                                                                                 if b and sha256(b) == o["sha256"] else "the bytes differ and the original file is no longer available")
                    row |= {"match": "within tolerance" if ok else "different", "detail": why}
                    if not ok and p.stat().st_size <= SNAPSHOT_MB * 1024 ** 2:
                        keep.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(p, keep / p.name)
                        row["repeat_kept_at"] = str(keep / p.name)
                rows.append(row)
        finally:
            for n, b in old.items():
                p = _full(folder, n)
                p.parent.mkdir(parents=True, exist_ok=True)
                if p.exists():
                    p.unlink()
                shutil.move(str(b), str(p))
    kinds = {x["match"] for x in rows}
    verdict = "run_failed" if res["status"] != "succeeded" else "matched_exactly" if kinds == {"identical"} else "matched_within_tolerance" if kinds <= {"identical", "within tolerance"} else "did_not_match"
    c = {"at": now(), "verdict": verdict, "tolerance": tolerance, "outputs": rows, "same_environment": env["same"], "exit_code": res["exit_code"], "seconds": res["seconds"], "printed_output_same": res["stdout_sha256"] == r["stdout_sha256"]}
    r["checks"].append(c)
    _save(folder, st)
    return {"run": run_id, **c, **({} if env["same"] else {"environment_changes": env}), **({"stderr_end": res["stderr"]} if verdict == "run_failed" else {}),
            "note": {"matched_exactly": "The repeat gave identical files on this computer. It does not show that the analysis is correct, or that another computer gives the same.",
                     "matched_within_tolerance": f"The repeat agrees within {tolerance}. Say this tolerance when you report it.",
                     "did_not_match": "The outputs differ. Look for unset seeds, dates or paths written into files, parallel work and changed packages.",
                     "run_failed": "The repeat stopped with an error."}[verdict]}


def log(folder, data) -> dict:
    """Record an experiment that was run elsewhere, as the researcher states it."""
    if not isinstance(data, dict) or not str(data.get("name") or "").strip():
        raise PhdriError("invalid_input", "Give the entry as an object with a name.", '{"name": "", "params": {}, "seed": 1, "metrics": {}, "inputs": [], "outputs": [], "note": "", "run": "R3"}')
    extra = set(data) - {"name", "params", "seed", "metrics", "inputs", "outputs", "note", "run"}
    if extra:
        raise PhdriError("invalid_input", f"Unknown field(s): {sorted(extra)}")
    st = _load(folder, False)
    if data.get("run"):
        _get(st, "runs", data["run"])
    e = {"id": _id(st, "X"), "at": now(), **data}
    for k in ("inputs", "outputs"):
        if k in data:
            e[k] = [_file(folder, f) for f in data[k]]
    st["log"].append(e)
    _save(folder, st)
    return {"entry": e, "note": ("" if e.get("seed") is not None else "No seed was given. ") + "Metrics are stored as stated, not computed or checked here."}


# ---------- questions about the record ----------

def trace(folder, file) -> dict:
    """Walk from a result back through the runs that made it to the registered data."""
    st, f = _load(folder), _file(folder, file)
    runs = [r for r in reversed(st["runs"]) if r["status"] == "succeeded"]

    def walk(path, digest, seen):
        n = {"file": path, "sha256": digest}
        d = next((d for d in st["datasets"] if d["sha256"] == digest), None)
        if d:
            n["dataset"] = {k: d[k] for k in ("id", "name", "parent", "note")}
        r = next((r for r in runs if any(o["sha256"] == digest and o.get("written") for o in r["outputs"])), None)
        if r and r["id"] not in seen:
            n["made_by"] = {"run": r["id"], "at": r["at"], "command": r["argv"], "seed": r["seed"], "environment": r["environment"], "git": r.get("git"), "code": r["code"],
                            "repeat_checks": [c["verdict"] for c in r["checks"]], "from": [walk(i["path"], i["sha256"], seen | {r["id"]}) for i in r["inputs"]]}
        elif not d:
            old = next((r["id"] for r in runs if any(o["path"] == path for o in r["outputs"])), None)
            n["origin"] = f"unknown: the content differs from what {old} wrote" if old else "unknown: no run or registered dataset has this content"
        return n

    chain, loose = walk(f["path"], f["sha256"], frozenset()), []

    def ends(n):
        if "origin" in n:
            loose.append(n["file"])
        for c in n.get("made_by", {}).get("from", []):
            ends(c)
        if "made_by" in n and not n["made_by"]["from"]:
            loose.append(f"{n['file']} (its run names no input)")
    ends(chain)
    return {"chain": chain, "complete": not loose, "open_ends": loose, "note": "Built from recorded hashes. An input that was not declared with --input cannot appear."}


def verify(folder) -> dict:
    """Which recorded files are still what they were?"""
    st, last = _load(folder), {}
    for x in sorted(st["datasets"] + st["runs"] + st["log"], key=lambda x: int(x["id"][1:])):
        for role, fs in (("dataset", [x] if x["id"][0] == "D" else []), *((k, x.get(k) or []) for k in ("inputs", "code", "outputs"))):
            for f in fs:
                if f.get("sha256"):
                    last[f["path"]] = {"path": f["path"], "recorded_in": x["id"], "role": role.rstrip("s") if role != "code" else "code", "sha256": f["sha256"]}
    rows = [{**{k: v[k] for k in ("path", "recorded_in", "role")}, "state": "missing" if not _full(folder, p).is_file() else "unchanged" if sha256(_full(folder, p)) == v["sha256"] else "changed"} for p, v in last.items()]
    off = [r for r in rows if r["state"] != "unchanged"]
    return {"files": len(rows), "unchanged": len(rows) - len(off), "problems": off, "all_unchanged": not off, "note": "Compared with the latest record of each file. Unchanged files are not proof that the analysis can be repeated."}


UNSEEDED = ("no seed", "seed set after first use", "a generator without a seed")
_PY = (r"\b(?:np|numpy)\.random\.(?!seed|default_rng|RandomState|Generator|SeedSequence)\w+|\brandom\.(?:random|randint|choices?|shuffle|sample|uniform|gauss|normalvariate|randrange)\s*\(|\btorch\.(?:rand|randn|randint|randperm)\s*\("
       r"|\btf\.random\.\w+|\bdefault_rng\(\s*\)|\.sample\(\s*(?:n|frac)\s*=|\b(?:train_test_split|KFold|StratifiedKFold|ShuffleSplit|RandomForest\w+|GradientBoosting\w+|KMeans|MLP\w+|TSNE|UMAP)\s*\(")
_PYSEED = r"\b(?:np|numpy)\.random\.seed\s*\(|\brandom\.seed\s*\(|\bdefault_rng\(\s*[^)\s]|\bRandomState\(\s*[^)\s]|manual_seed\s*\(|tf\.random\.set_seed|\bset_seed\s*\(|random_state\s*=\s*(?!None)\w+|seed_everything|PHDRI_SEED"
_GEN = r"(\w+(?:\.\w+)?)\s*(?::[^=\n]+)?=\s*(?:\w+\.)*(?:default_rng\s*\(|RandomState\s*\(|(?<=random\.)Random\s*\(|(?<=random\.)Generator\s*\(|Generator\s*\((?=\s*(?:\w+\.)*(?:PCG64|MT19937|Philox|SFC64)))(.*)"
_GENUSE = r"(?<![\w.])(?:{})\.(?:random|integers|normal|standard_normal|uniform|binomial|poisson|choices?|permut\w+|shuffle|exponential|gamma|beta|lognormal|multivariate_normal|multinomial|geometric|laplace|gumbel|weibull|rand|randn|randint|sample|gauss|\w*_?normal|t|f|chisquare|triangular|vonmises|bytes|spawn|random_sample)\s*\("
_R = r"\b(?:sample|sample\.int|rnorm|runif|rbinom|rpois|rexp|rgamma|rbeta|rt|rchisq|boot|kmeans|randomForest|createDataPartition|sample_n|sample_frac|slice_sample|mice|brm|stan)\s*\("
_RSEED = r"\bset\.seed\s*\(|\bseed\s*=\s*\d"


def _strip(code):
    code = re.sub(r"(?m)^\s*[%!].*$", "", code)
    return "\n".join(re.sub(r"\s*#.*$", "", l) if not re.search(r"['\"].*#.*['\"]", l) else l for l in code.split("\n"))


def _generators(lines) -> tuple[list, list, list]:
    """Generators kept in a variable: lines that draw from one, lines that make one with a seed, and lines that make one without."""
    made = [(i, m[1], m[2].strip()) for i, l in enumerate(lines, 1) if (m := re.search(_GEN, l))]
    names = {n for _, n, _ in made} | {"rng"}
    rx = _GENUSE.format("|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)))
    free = lambda a: bool(re.match(r"(?:seed\s*=\s*)?(?:None\s*)?\)|(?:\w+\.)*(?:PCG64|MT19937|Philox|SFC64)\w*\(\s*\)", a))
    return [i for i, l in enumerate(lines, 1) if re.search(rx, l)], [i for i, _, a in made if not free(a)], [i for i, _, a in made if free(a)]


def scan_seeds(paths) -> dict:
    from .documents import read_text

    files, out = [], []
    for x in paths:
        p = check_path(x)
        files += sorted(f for f in p.rglob("*") if f.suffix.lower() in (".py", ".r", ".rmd", ".qmd", ".ipynb") and not any(q.startswith(".") for q in f.relative_to(p).parts)) if p.is_dir() else [p]
    if not files:
        raise PhdriError("no_scripts", "No Python, R or notebook files were found.")
    for f in files:
        ext = f.suffix.lower()
        if ext not in (".py", ".r", ".rmd", ".qmd", ".ipynb"):
            out.append({"file": f.name, "state": "not scanned", "random_lines": [], "seed_lines": []})
            continue
        t = read_text(f)
        isr = ext in (".r", ".rmd")
        if ext == ".ipynb":
            nb = _notebook(f)
            isr = "r" in [str((nb.get("metadata", {}).get(k) or {}).get(n) or "").lower() for k, n in (("kernelspec", "language"), ("language_info", "name"))]
            t = "\n".join("".join(c.get("source", "")) for c in nb["cells"] if c.get("cell_type") == "code")
        L = _strip(t).split("\n")
        rx, sx = (_R, _RSEED) if isr else (_PY + "|" + _R, _PYSEED + "|" + _RSEED) if ext == ".qmd" else (_PY, _PYSEED)
        rand, seed = [i for i, l in enumerate(L, 1) if re.search(rx, l)], [i for i, l in enumerate(L, 1) if re.search(sx, l)]
        state = "no random use found" if not rand else "no seed" if not seed else "seed set after first use" if min(seed) > min(rand) and "random_state" not in L[min(seed) - 1] else "seed found"
        if not isr:
            use, seeded, unseeded = _generators(L)
            seed = [i for i in seed if i not in unseeded]
            if unseeded:
                state = "no seed" if not seed else "a generator without a seed"
            elif use and state == "no random use found":
                state = "seed found" if seeded else "generator made elsewhere"
            rand, seed = sorted({*rand, *use, *unseeded}), sorted({*seed, *seeded})
        out.append({"file": f.name, "state": state, "random_lines": rand[:20], "seed_lines": seed[:20]})
    return {"files": out, "need_attention": [x["file"] for x in out if x["state"] in UNSEEDED],
            "note": "Pattern scan. It cannot see random numbers used inside other packages, and a seed does not fix parallel or GPU order."}


def _notebook(path) -> dict:
    nb = read_json(path)
    if not isinstance(nb, dict) or not isinstance(nb.get("cells"), list):
        raise PhdriError("bad_format", f"'{Path(path).name}' is not a notebook in format 4.")
    return nb


def notebook(path) -> dict:
    """Could this notebook have produced its outputs by running from top to bottom?"""
    nb = _notebook(path)
    code = [(i, c) for i, c in enumerate(nb["cells"], 1) if c.get("cell_type") == "code" and "".join(c.get("source", "")).strip()]
    counts = [(i, c.get("execution_count")) for i, c in code]
    ran = [n for _, n in counts if n]
    src = "\n".join("".join(c.get("source", "")) for _, c in code)
    issues = []
    if not ran:
        issues.append("No cell has been run, so there are no results to reproduce yet.")
    else:
        if [i for i, n in counts if not n]:
            issues.append(f"Cells not run: {[i for i, n in counts if not n]}.")
        if ran != sorted(ran):
            issues.append("Cells were run out of order.")
        elif ran != list(range(1, len(ran) + 1)):
            issues.append("The run numbers have jumps: cells were run again, or deleted after running.")
    bad = [i for i, c in code if any(o.get("output_type") == "error" for o in c.get("outputs", []))]
    if bad:
        issues.append(f"Cells that ended with an error: {bad}.")
    if re.search(r"['\"](?:[A-Za-z]:[\\/]|/(?:home|Users|mnt)/)", src):
        issues.append("The code uses a path that exists on one computer only.")
    seeds = scan_seeds([path])["files"][0]
    if seeds["state"] in UNSEEDED:
        issues.append(f"Random numbers: {seeds['state']}.")
    return {"notebook": Path(path).name, "code_cells": len(code), "run_in_order": bool(ran) and ran == list(range(1, len(code) + 1)), "issues": issues, "random_seed": seeds["state"], "ready_to_repeat": not issues,
            "note": "Read from the saved file; nothing was executed. Restart the kernel and run all cells to confirm."}


def report(folder, out) -> dict:
    st, v = _load(folder), verify(folder)
    dst = _full(folder, out)
    if dst.suffix.lower() != ".md":
        raise PhdriError("bad_format", "The report is written as .md.")
    if dst.exists():
        raise PhdriError("would_overwrite", f"'{dst.name}' already exists.", "Choose a new file name.")
    esc = lambda x: str(x if x is not None else "").replace("|", "\\|").replace("\n", " ")
    table = lambda head, rows: ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(esc, r)) + " |" for r in rows] + [""] if rows else ["None recorded.", ""]
    good = [r for r in st["runs"] if r["checks"] and r["checks"][-1]["verdict"].startswith("matched")]
    ok = [r for r in st["runs"] if r["status"] == "succeeded"]
    L = ["# Reproducibility report", "", f"Generated {now()} from the project record.", "", "## Result", "",
         f"{len(good)} of {len(ok)} successful run(s) were repeated with matching outputs. " + ("The others have not been shown to be repeatable." if len(good) < len(ok) else "") if ok else "No successful run is recorded, so nothing has been shown to be repeatable.", ""]
    L += ["## Data", ""] + table(["ID", "Name", "Rows", "Columns", "SHA-256", "From", "Note"], [[d["id"], d["name"], d["rows"], len(d["columns"]), d["sha256"][:16], d["parent"], d["note"]] for d in st["datasets"]])
    L += ["## Runs", ""] + table(["ID", "Command", "Status", "Seed", "Outputs", "Last repeat"], [[r["id"], " ".join(r["argv"]), r["status"], r["seed"], ", ".join(o["path"] for o in r["outputs"]),
                                 (lambda c: c["verdict"].replace("_", " ") + (f" ({c['tolerance']})" if c["verdict"] == "matched_within_tolerance" else "") + ("" if c["same_environment"] else ", other environment"))(r["checks"][-1]) if r["checks"] else "not repeated"] for r in st["runs"]])
    L += ["## Experiments stated by the researcher", ""] + table(["ID", "Name", "Seed", "Parameters", "Metrics"], [[x["id"], x["name"], x.get("seed"), json.dumps(x.get("params") or {}), json.dumps(x.get("metrics") or {})] for x in st["log"]])
    L += ["## Environments", ""] + table(["ID", "Python", "Platform", "Packages", "R"], [[e["id"], e["python"], e["platform"], len(e["packages"]), (e.get("r") or {}).get("version")] for e in st["environments"]])
    open_ = [f"`{p['path']}` is {p['state']} since {p['recorded_in']}." for p in v["problems"]] + [f"{r['id']}: {w}" for r in st["runs"] for w in r.get("warnings", [])]
    L += ["## Open problems", ""] + ([f"- {x}" for x in dict.fromkeys(open_)] or ["None found by the checks."]) + [""]
    L += ["## What this does not cover", "", "- Whether the method, the code or the conclusions are correct.", "- Another computer, unless a repeat in another environment is listed above.", "- Files, services and manual steps that were not declared.",
          "- Hardware, drivers and system libraries.", "- Replication, which means new data."] + (["- Experiments in the stated list: their numbers were not checked."] if st["log"] else []) + [""]
    write_atomic(dst, "\n".join(L))
    return {"file": str(dst), "runs": len(st["runs"]), "successful": len(ok), "repeated_with_match": len(good), "open_problems": len(dict.fromkeys(open_))}


def show(folder) -> dict:
    st = _load(folder)
    return {"datasets": st["datasets"], "environments": [{k: e[k] for k in ("id", "at", "python", "platform")} for e in st["environments"]],
            "runs": [{**{k: r[k] for k in ("id", "at", "argv", "status", "seed")}, "outputs": [o["path"] for o in r["outputs"]], "last_repeat": r["checks"][-1]["verdict"] if r["checks"] else None} for r in st["runs"]], "log": st["log"]}
