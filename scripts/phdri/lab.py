"""Laboratory record: an append-only log in which every line carries the hash of the line before it.

Nothing is edited or deleted; a mistake is corrected by a new entry. This shows accidental and casual changes.
It is not a validated electronic record system (GxP, 21 CFR Part 11): names are declared, there are no signatures,
and someone who rewrites the whole file can also rewrite every hash.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path

from . import ROOT
from .common import PhdriError, check_path, clean, need, now, sha256, write_atomic

NOTICE = "This is a working record, not a validated electronic record system. Follow your institution's record, ethics and safety rules; this tool does not judge whether work is safe."
PREFIX = {"entry": "N", "correction": "N", "protocol": "P", "approval": "A", "equipment": "Q", "calibration": "C", "sample": "S", "sample_event": "SE", "experiment": "E",
          "experiment_event": "EE", "booking": "B", "cancel_booking": "BC", "deviation": "D", "deviation_update": "DU"}
SOON = 30


def _file(folder) -> Path:
    return check_path(Path(folder) / ".phd-research" / "lab.jsonl", must_exist=False)


def _digest(e: dict) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in e.items() if k != "hash"}, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def _lines(folder) -> list[bytes]:
    f = _file(folder)
    if not f.exists():
        raise PhdriError("no_lab_record", f"No laboratory record in '{folder}'.", "Start one with: phd.py lab init DIR --name NAME --by YOU")
    return [x for x in f.read_bytes().split(b"\n") if x.strip()]


def verify(folder, head: str | None = None) -> dict:
    """Recompute every hash. With an earlier head hash, also show that nothing was cut from the end."""
    problems, prev, hashes, n = [], "", [], 0
    for n, raw in enumerate(_lines(folder), 1):
        try:
            e = json.loads(raw.decode("utf-8"))
            if not isinstance(e, dict):
                raise ValueError("not an object")
        except ValueError:
            problems.append({"line": n, "problem": "not readable"})
            prev = None
            continue
        if e.get("seq") != n:
            problems.append({"line": n, "id": e.get("id"), "problem": f"numbered {e.get('seq')}, expected {n}; a line was added, removed or moved"})
        if _digest(e) != e.get("hash"):
            problems.append({"line": n, "id": e.get("id"), "problem": "content does not match its hash; it was changed after it was written"})
        if prev is not None and e.get("prev") != prev:
            problems.append({"line": n, "id": e.get("id"), "problem": "does not follow from the line before it"})
        prev = e.get("hash")
        hashes.append(prev)
    if not n:
        problems.append({"line": None, "problem": "the record is empty, although a started record always has a first line"})
    if head and head not in hashes:
        problems.append({"line": None, "problem": "the earlier head hash is not in the record; lines were removed or rewritten since it was noted"})
    return {"intact": not problems, "lines": n, "head": prev, "problems": problems,
            "note": "Keep the head hash somewhere else, such as a dated email to your supervisor. Without it, lines cut from the end cannot be detected."}


def _load(folder) -> list[dict]:
    v = verify(folder)
    if not v["intact"]:
        raise PhdriError("record_altered", f"The laboratory record fails its check: {v['problems'][0]['problem']} (line {v['problems'][0]['line']}).", "Run lab verify. Keep the file as it is and restore a backup copy.")
    return [json.loads(x.decode("utf-8")) for x in _lines(folder)]


@contextmanager
def _lock(f: Path):
    lock = f.with_suffix(".lock")
    for _ in range(100):
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except (FileExistsError, PermissionError):
            time.sleep(.05)
    else:
        raise PhdriError("record_busy", "Another program is writing to the laboratory record.", f"If nothing else is running, delete '{lock}'.")
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def _check(kind, data):
    schema = json.loads((ROOT / "schemas" / "lab.schema.json").read_text(encoding="utf-8"))
    errors = sorted(need("jsonschema").Draft202012Validator({"$defs": schema["$defs"], "$ref": f"#/$defs/{kind}"}).iter_errors(data), key=lambda e: list(map(str, e.path)))
    if errors:
        fields = schema["$defs"][kind]
        raise PhdriError("invalid_input", f"{kind}: {errors[0].message}", f"Required: {fields['required']}. Also possible: {sorted(set(fields['properties']) - set(fields['required']))}.")


def _append(f: Path, events: list, by, kind, data) -> dict:
    n = sum(PREFIX.get(e["kind"]) == PREFIX.get(kind) for e in events) + 1
    e = {"seq": len(events) + 1, "at": now(), "by": by.strip(), "kind": kind, "id": f"{PREFIX[kind]}{n}" if kind in PREFIX else "LAB", "data": data, "prev": events[-1]["hash"] if events else ""}
    e["hash"] = _digest(e)
    with open(f, "ab") as fh:
        fh.write(json.dumps(e, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n")
        fh.flush()
        os.fsync(fh.fileno())
    return e


def init(folder, name, by) -> dict:
    f = _file(folder)
    if f.exists():
        raise PhdriError("lab_exists", f"'{folder}' already has a laboratory record.")
    _who(by)
    _check("init", {"name": name})
    f.parent.mkdir(parents=True, exist_ok=True)
    if not (f.parent / ".gitignore").exists():
        write_atomic(f.parent / ".gitignore", "*\n")
    e = _append(f, [], by, "init", {"name": name})
    return {"record": str(f), "head": e["hash"], "note": NOTICE}


def _who(by):
    if not str(by or "").strip():
        raise PhdriError("invalid_input", "Say who is making this entry.", "Use --by with a name or initials.")


def _day(text, name="date") -> dt.date:
    try:
        return dt.date.fromisoformat(text)
    except ValueError as exc:
        raise PhdriError("invalid_input", f"'{name}' is not a real date: {text}") from exc


def state(events: list) -> dict:
    """Replay the log into the present state of each thing."""
    s = {k: {} for k in ("entries", "protocols", "equipment", "samples", "experiments", "bookings", "deviations")}
    for e in events:
        k, d, i = e["kind"], e["data"], e["id"]
        meta = {"id": i, "at": e["at"], "by": e["by"]}
        if k in ("entry", "correction"):
            s["entries"][i] = {**meta, **d, "corrected_by": []}
            if k == "correction":
                s["entries"][d["corrects"]]["corrected_by"].append(i)
        elif k == "protocol":
            if d.get("protocol"):
                i = d["protocol"]
            p = s["protocols"].setdefault(i, {"id": i, "versions": []})
            p.update(title=d["title"], latest=d["version"])
            p["versions"].append({**meta, **{x: d.get(x) for x in ("version", "files", "change", "hazards")}, "approval_required": d.get("approval_required", True), "approvals": []})
        elif k == "approval":
            s["protocols"][d["protocol"]]["versions"][d["version"] - 1]["approvals"].append({**meta, **d})
        elif k == "equipment":
            s["equipment"][i] = {**meta, **d, "calibrations": []}
        elif k == "calibration":
            s["equipment"][d["equipment"]]["calibrations"].append({**meta, **d})
        elif k == "sample":
            s["samples"][i] = {**meta, "holder": e["by"], **d, "status": "available", "custody": [{**meta, "action": "registered", "location": d["location"], "holder": d.get("holder", e["by"])}]}
        elif k == "sample_event":
            x = s["samples"][d["sample"]]
            x.update({f: d[f] for f in ("location", "holder") if f in d})
            x["status"] = {"used": "in use", "disposed": "disposed"}.get(d["action"], x["status"])
            x["custody"].append({**meta, **{a: b for a, b in d.items() if a != "sample"}})
        elif k == "experiment":
            s["experiments"][i] = {**meta, "samples": [], "equipment": [], **d, "status": "planned", "history": []}
        elif k == "experiment_event":
            s["experiments"][d["experiment"]]["status"] = d["status"]
            s["experiments"][d["experiment"]]["history"].append({**meta, **d})
        elif k == "booking":
            s["bookings"][i] = {**meta, **d, "cancelled": False}
        elif k == "cancel_booking":
            s["bookings"][d["booking"]]["cancelled"] = True
        elif k == "deviation":
            s["deviations"][i] = {**meta, **d, "status": "open", "updates": []}
        elif k == "deviation_update":
            x = s["deviations"][d["deviation"]]
            x.update({f: d[f] for f in ("impact", "cause", "corrective_action") if f in d})
            x["status"] = "closed" if d.get("close") else x["status"]
            x["updates"].append({**meta, **d})
    return s


def calibration(q: dict, day: dt.date) -> dict:
    done = [c for c in q["calibrations"] if _day(c["date"]) <= day]
    if not done:
        return {"state": "never_calibrated" if q.get("calibration_interval_days") else "not_tracked", "due": None}
    last = max(done, key=lambda c: (c["date"], int(c["id"][1:])))
    due = last.get("due") or (str(_day(last["date"]) + dt.timedelta(q["calibration_interval_days"])) if q.get("calibration_interval_days") else None)
    st = "failed" if last["result"] == "fail" else "no_due_date" if due is None else "overdue" if _day(due) < day else "due_soon" if (_day(due) - day).days <= SOON else "in_date"
    return {"state": st, "due": due, "last": last["date"], "reference": last["reference"]}


def _approval(p: dict, version: int, day: dt.date) -> dict:
    v = p["versions"][version - 1]
    good = [a for a in v["approvals"] if _day(a["date"]) <= day and (not a.get("expires") or _day(a["expires"]) >= day)]
    st = "recorded" if good else "expired" if v["approvals"] else "none_recorded"
    return {"state": st, "required": v["approval_required"], "approvals": v["approvals"]}


def _get(s, group, key, what):
    if key not in s[group]:
        raise PhdriError("not_found", f"No {what} '{key}' in this record.", f"Known: {', '.join(s[group]) or 'none'}")
    return s[group][key]


def _rules(s, kind, d, by, today) -> list[str]:
    """Checks that depend on what is already recorded. Returns warnings; raises when the entry must not be made."""
    warn = []
    if d.get("experiment"):
        x = _get(s, "experiments", d["experiment"], "experiment")
    if kind == "correction":
        _get(s, "entries", d["corrects"], "notebook entry")
    elif kind == "protocol":
        if d.get("protocol"):
            p = _get(s, "protocols", d["protocol"], "protocol")
            d["version"] = p["latest"] + 1
            if not d.get("change"):
                raise PhdriError("invalid_input", "A new protocol version needs 'change': what is different and why.")
            if d["files"][0]["sha256"] == p["versions"][-1]["files"][0]["sha256"]:
                raise PhdriError("invalid_input", "This file is identical to the current version.")
        else:
            d["version"] = 1
        warn.append("Approval of an earlier version does not carry over to this one." if d["version"] > 1 else "No approval is recorded for this protocol yet.")
    elif kind == "approval":
        p = _get(s, "protocols", d["protocol"], "protocol")
        if not 1 <= d["version"] <= p["latest"]:
            raise PhdriError("not_found", f"{d['protocol']} has no version {d['version']}.")
        if _day(d["date"]) > today or (d.get("expires") and _day(d["expires"]) < _day(d["date"])):
            raise PhdriError("invalid_input", "The approval date is in the future, or after its expiry.")
        if not d.get("files"):
            warn.append("The approval letter is not attached. Only its reference is recorded.")
        warn.append("This records what the document says. It does not confirm it with the committee.")
    elif kind == "calibration":
        _get(s, "equipment", d["equipment"], "equipment")
        if _day(d["date"]) > today:
            raise PhdriError("invalid_input", "A calibration cannot be recorded before it is done.")
        if d.get("due") and _day(d["due"], "due") <= _day(d["date"]):
            raise PhdriError("invalid_input", "'due' must be after the calibration date.")
        if d["result"] == "fail":
            warn.append("Check measurements made since the last pass, and record a deviation for each affected experiment.")
    elif kind == "sample":
        if d.get("parent"):
            _get(s, "samples", d["parent"], "sample")
        if d.get("hazards"):
            warn.append("Hazards are noted for the record only. Follow your safety officer's instructions for handling and disposal.")
    elif kind == "sample_event":
        if _get(s, "samples", d["sample"], "sample")["status"] == "disposed":
            raise PhdriError("invalid_state", f"{d['sample']} was already disposed of.")
    elif kind == "experiment":
        p = _get(s, "protocols", d["protocol"], "protocol")
        d.setdefault("version", p["latest"])
        if not 1 <= d["version"] <= p["latest"]:
            raise PhdriError("not_found", f"{d['protocol']} has no version {d['version']}.")
        if d["version"] < p["latest"]:
            warn.append(f"Version {d['version']} is not the latest ({p['latest']}).")
        for i in d.get("samples", []):
            if _get(s, "samples", i, "sample")["status"] == "disposed":
                raise PhdriError("invalid_state", f"{i} was disposed of.")
        for i in d.get("equipment", []):
            _get(s, "equipment", i, "equipment")
    elif kind == "experiment_event":
        nexts = {"planned": ("started", "abandoned"), "started": ("completed", "abandoned")}.get(x["status"], ())
        if d["status"] not in nexts:
            raise PhdriError("invalid_state", f"{x['id']} is {x['status']}; it cannot become {d['status']}.", f"Possible: {', '.join(nexts) or 'none, add a notebook entry instead'}.")
        if d["status"] == "started":
            a = _approval(s["protocols"][x["protocol"]], x["version"], today)
            if a["required"] and a["state"] != "recorded":
                raise PhdriError("approval_required", f"Protocol {x['protocol']} version {x['version']} has no current approval on record ({a['state']}).",
                                 "Record the approval with its reference, or, if your institution requires none, a new protocol version with approval_required false.")
            gone = [i for i in x["samples"] if s["samples"][i]["status"] == "disposed"]
            if gone:
                raise PhdriError("invalid_state", f"Sample(s) {gone} were disposed of.")
            bad = {i: c["state"] for i in x["equipment"] if (c := calibration(s["equipment"][i], today))["state"] in ("failed", "overdue", "never_calibrated")}
            if bad:
                text = ", ".join(f"{i} ({v.replace('_', ' ')})" for i, v in bad.items())
                if not d.get("override_reason"):
                    raise PhdriError("out_of_calibration", f"Equipment is out of calibration: {text}.", "Calibrate it, use other equipment, or give 'override_reason', which is kept in the record.")
                warn.append(f"Started with equipment out of calibration: {text}. Record a deviation.")
            warn += [f"No calibration is tracked for {i}." for i in x["equipment"] if calibration(s["equipment"][i], today)["state"] == "not_tracked"]
        elif d["status"] == "completed":
            openers = [i for i, v in s["deviations"].items() if v["experiment"] == x["id"] and v["status"] == "open"]
            warn += [f"Open deviation(s): {', '.join(openers)}."] if openers else []
    elif kind == "booking":
        q = _get(s, "equipment", d["equipment"], "equipment")
        try:
            a, b = dt.datetime.fromisoformat(d["start"]), dt.datetime.fromisoformat(d["end"])
        except ValueError as exc:
            raise PhdriError("invalid_input", "start and end are written YYYY-MM-DDTHH:MM, in local time.") from exc
        if a >= b:
            raise PhdriError("invalid_input", "The booking ends before it starts.")
        clash = [v for v in s["bookings"].values() if not v["cancelled"] and v["equipment"] == d["equipment"] and v["start"] < d["end"] and d["start"] < v["end"]]
        if clash:
            raise PhdriError("booking_conflict", f"{q['name']} is already booked: " + "; ".join(f"{v['id']} {v['start']} to {v['end']} by {v['by']}" for v in clash))
        c = calibration(q, max(b.date(), today))
        if c["state"] in ("failed", "overdue", "never_calibrated"):
            warn.append(f"{q['name']} will be out of calibration at that time ({c['state'].replace('_', ' ')}).")
    elif kind == "cancel_booking":
        if _get(s, "bookings", d["booking"], "booking")["cancelled"]:
            raise PhdriError("invalid_state", f"{d['booking']} is already cancelled.")
    elif kind == "deviation":
        for i in d.get("affected_entries", []):
            _get(s, "entries", i, "notebook entry")
        if not d.get("impact"):
            warn.append("State the impact on the results before closing this deviation.")
    elif kind == "deviation_update":
        v = _get(s, "deviations", d["deviation"], "deviation")
        if v["status"] == "closed":
            raise PhdriError("invalid_state", f"{v['id']} is closed. Record a new deviation.")
        if d.get("close") and not all({**v, **d}.get(k) for k in ("impact", "corrective_action")):
            raise PhdriError("invalid_input", "A deviation can be closed only with an impact and a corrective action.")
    return warn


def record(folder, by, kind, data, today=None) -> dict:
    """Add one event. File paths in 'files' are hashed; the files stay where they are."""
    if kind not in PREFIX:
        raise PhdriError("invalid_input", f"Unknown type '{kind}'.", "Use: " + ", ".join(PREFIX))
    _who(by)
    if not isinstance(data, dict):
        raise PhdriError("invalid_input", "The data must be a JSON object.")
    d, day = dict(data), _day(today) if today else dt.date.today()
    if "warnings" in d or (kind == "protocol" and "version" in d):
        raise PhdriError("invalid_input", "'version' of a protocol and 'warnings' are set automatically.")
    if "files" in d:
        if not isinstance(d["files"], list) or not all(isinstance(x, str) for x in d["files"]):
            raise PhdriError("invalid_input", "'files' is a list of paths.")
        paths = [check_path(x) for x in d["files"]]
        if any(not p.is_file() for p in paths):
            raise PhdriError("invalid_input", "Every item in 'files' must be a file, not a folder.")
        d["files"] = [{"name": p.name, "path": str(p), "sha256": sha256(p)} for p in paths]
    _check(kind, {**({"version": 1} if kind in ("protocol", "experiment") else {}), **d})
    f = _file(folder)
    _lines(folder)
    with _lock(f):
        events = _load(folder)
        warn = _rules(state(events), kind, d, by, day)
        if kind == "experiment_event" and warn:
            d["warnings"] = warn
        _check(kind, d)
        e = _append(f, events, by, kind, d)
    return clean({"id": e["id"], "type": kind, "at": e["at"], "data": d, "warnings": warn, "head": e["hash"]})


def show(folder, group=None, key=None) -> dict:
    s = state(_load(folder))
    if group and group not in s:
        raise PhdriError("invalid_input", f"Unknown group '{group}'.", "Use: " + ", ".join(s))
    if key:
        hit = next((s[g][key] for g in ([group] if group else s) if key in s[g]), None)
        if hit is None:
            raise PhdriError("not_found", f"No '{key}' in this record.")
        return clean(hit)
    return clean({g: list(v.values()) for g, v in s.items() if not group or g == group})


def status(folder, today=None) -> dict:
    """What needs attention: calibration, approvals, open deviations, bookings and changed files."""
    events, day = _load(folder), _day(today) if today else dt.date.today()
    s = state(events)
    cal = [{"id": q["id"], "name": q["name"], **calibration(q, day)} for q in s["equipment"].values()]
    approvals = []
    for p in s["protocols"].values():
        a = _approval(p, p["latest"], day)
        approvals.append({"id": p["id"], "title": p["title"], "version": p["latest"], "required": a["required"], "approval": a["state"], "references": [x["reference"] for x in a["approvals"]]})
    changed = []
    for e in events:
        for x in e["data"].get("files", []):
            q = Path(x["path"])
            if not q.exists() or sha256(q) != x["sha256"]:
                changed.append({"entry": e["id"], "file": x["name"], "problem": "changed since it was recorded" if q.exists() else "not found at its recorded place"})
    return clean({"laboratory": events[0]["data"]["name"], "as_of": str(day), "calibration": cal, "calibration_attention": [c["id"] for c in cal if c["state"] in ("failed", "overdue", "never_calibrated", "due_soon")],
                  "protocols": approvals, "experiments": [{k: x[k] for k in ("id", "title", "status")} for x in s["experiments"].values()],
                  "open_deviations": [{k: v.get(k) for k in ("id", "experiment", "what", "impact", "corrective_action")} for v in s["deviations"].values() if v["status"] == "open"],
                  "coming_bookings": sorted([{k: b.get(k) for k in ("id", "equipment", "start", "end", "by", "experiment")} for b in s["bookings"].values() if not b["cancelled"] and b["end"][:10] >= str(day)], key=lambda b: b["start"]),
                  "changed_files": changed, "head": events[-1]["hash"], "note": NOTICE})


def report(folder, experiment, out, today=None) -> dict:
    """Write one experiment, with everything linked to it, as Markdown."""
    dst = check_path(out, must_exist=False)
    if dst.suffix.lower() != ".md":
        raise PhdriError("bad_format", "The report is written as .md.")
    if dst.exists():
        raise PhdriError("would_overwrite", f"'{dst.name}' already exists.", "Choose a new file name.")
    events = _load(folder)
    s = state(events)
    x, day = _get(s, "experiments", experiment, "experiment"), _day(today) if today else dt.date.today()
    p = s["protocols"][x["protocol"]]
    v, a = p["versions"][x["version"] - 1], _approval(p, x["version"], day)
    files = lambda fs: "".join(f"\n  - File {f['name']}, SHA-256 `{f['sha256']}`" for f in fs or [])
    L = [f"# {x['id']}: {x['title']}", "", f"Laboratory: {events[0]['data']['name']}. Status: {x['status']}. Planned {x['at']} by {x['by']}.", ""]
    L += [x["purpose"], ""] if x.get("purpose") else []
    L += ["## Protocol", "", f"{p['id']}, {p['title']}, version {x['version']}." + files(v["files"]), ""]
    L += [f"- Approval on record: {i['approver']}, reference {i['reference']}, {i['date']}" + (f", expires {i['expires']}" if i.get("expires") else "") + files(i.get("files")) for i in a["approvals"]] or \
         ["No approval is recorded." + ("" if a["required"] else " The protocol is marked as not needing one.")]
    L += ["", "## Equipment", ""] + ([f"- {i}, {s['equipment'][i]['name']}: calibration {(c := calibration(s['equipment'][i], day))['state'].replace('_', ' ')}" + (f", last {c['last']} (reference {c['reference']})" if c.get("last") else "") +
                                      (f", due {c['due']}" if c.get("due") else "") for i in x["equipment"]] or ["None recorded."]) + ["", f"Calibration is shown as on {day}."]
    L += ["", "## Samples", ""] + ([f"- {i}, {s['samples'][i]['name']}: {s['samples'][i]['status']}, at {s['samples'][i]['location']}, held by {s['samples'][i]['holder']}" + (f", from {s['samples'][i]['parent']}" if s["samples"][i].get("parent") else "") for i in x["samples"]] or ["None recorded."])
    L += ["", "## History", ""] + ([f"- {h['at']}, {h['by']}: {h['status']}" + (f". {h['note']}" if h.get("note") else "") + (f". Override: {h['override_reason']}" if h.get("override_reason") else "") + "".join(f"\n  - Warning: {w}" for w in h.get("warnings", [])) + files(h.get("files")) for h in x["history"]] or ["Not started."])
    mine = [n for n in s["entries"].values() if n.get("experiment") == experiment]
    ids = {n["id"] for n in mine}
    for n in s["entries"].values():  # corrections, and corrections of corrections
        if n.get("corrects") in ids:
            ids.add(n["id"])
            mine.append(n)
    L += ["", "## Notebook", ""]
    for n in sorted(mine, key=lambda n: int(n["id"][1:])):
        L += [f"### {n['id']}" + (f" (corrects {n['corrects']})" if n.get("corrects") else f": {n['title']}"), "", f"{n['at']}, {n['by']}" + (f". Corrected by {', '.join(n['corrected_by'])}" if n["corrected_by"] else ""), "", n["text"] + (f"\n\nReason for the correction: {n['reason']}" if n.get("reason") else "") + files(n.get("files")), ""]
    dev = [d for d in s["deviations"].values() if d["experiment"] == experiment]
    L += ["## Deviations", ""] + ([f"- {d['id']} ({d['status']}): {d['what']}\n  - Impact: {d.get('impact') or 'not stated'}\n  - Cause: {d.get('cause') or 'not stated'}\n  - Corrective action: {d.get('corrective_action') or 'not stated'}" for d in dev] or ["None recorded."])
    L += ["", "## Record", "", f"The chain of {len(events)} lines was intact when this was written ({now()}). Head hash: `{events[-1]['hash']}`.", "", NOTICE, ""]
    write_atomic(dst, "\n".join(L))
    return {"file": str(dst), "entries": len(mine), "deviations": len(dev), "head": events[-1]["hash"]}
