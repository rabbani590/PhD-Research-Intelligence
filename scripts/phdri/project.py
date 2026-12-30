"""Local project memory: milestones, feedback, meetings, notes and decisions.

Roles are declared by the caller, not authenticated. They prevent mistakes; they are not access control.
Anyone who can open the folder can read the file, private notes included.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from .common import PhdriError, check_path, clean, now, read_json, validate, write_atomic

STUDENT, SUPERVISOR = "student", "supervisor"
MILESTONE = ("planned", "in_progress", "submitted", "approved", "revisions_requested")
VERSIONED = {"question", "method", "dataset", "chapter", "publication", "conclusion", "decision", "milestone"}  # earlier wording is kept
ISSUES = ("false_citation", "unsupported_claim", "calculation_error", "failed_workflow", "other")
ADD = {STUDENT: {"milestone", "action", "note", "document", "meeting", "decision", "question", "method", "dataset", "chapter", "publication", "conclusion", "issue"}, SUPERVISOR: {"feedback", "meeting", "action", "issue"}}
DEFAULTS = {"question": {"status": "open"}, "method": {"status": "proposed"}, "dataset": {"status": "planned"}, "chapter": {"status": "not_started"}, "publication": {"status": "planned"}, "conclusion": {"status": "draft"}, "issue": {"status": "open"}, "milestone": {"status": "planned"}, "action": {"status": "open"}, "feedback": {"status": "open"}, "note": {"visibility": "private"}}
FIXED = {"id", "type", "created", "created_by", "history", "updated"}


def _role(role):
    if role not in ADD:
        raise PhdriError("invalid_input", f"Unknown role '{role}'.", "Use student or supervisor.")
    return role


def store(folder, must_exist=True) -> Path:
    p = check_path(Path(folder) / ".phd-research" / "project.json", must_exist=False)
    if must_exist and not p.exists():
        raise PhdriError("no_project", f"No research project in '{folder}'.", "Create one with: phd.py project init")
    return p


def _load(folder) -> dict:
    return validate(read_json(store(folder)), "project")


def _deny(msg, hint=""):
    raise PhdriError("permission_denied", msg, hint)


def _date(data):
    for k in ("due", "date"):
        if data.get(k):
            try:
                dt.date.fromisoformat(data[k])
            except (TypeError, ValueError) as exc:
                raise PhdriError("invalid_input", f"'{k}' must be a real date written YYYY-MM-DD.") from exc


def _save(folder, data, role, action, item=None, fields=None):
    data["audit"].append({"at": now(), "role": role, "action": action, "id": item, "fields": sorted(fields or [])})
    validate(data, "project")
    write_atomic(store(folder, False), json.dumps(data, indent=2, ensure_ascii=False))


def init(folder, title, discipline=None, approach=None) -> dict:
    d = check_path(folder, must_exist=False)
    if store(d, False).exists():
        raise PhdriError("project_exists", f"'{d}' already holds a research project.", "Use project show.")
    if not str(title or "").strip():
        raise PhdriError("invalid_input", "The project needs a title.")
    data = {"schema_version": 1, "title": title.strip(), "discipline": discipline, "approach": approach, "created": now(), "next_id": 1, "items": [], "audit": []}
    _save(d, data, STUDENT, "init")
    write_atomic(d / ".phd-research" / ".gitignore", "*\n")
    return {"project": data["title"], "store": str(store(d)), "note": "Stored on this computer only. Roles are declared, not authenticated."}


def _view(data, role) -> list[dict]:
    if role == STUDENT:
        return data["items"]
    return [i for i in data["items"] if not (i["created_by"] == STUDENT and i.get("visibility") == "private")]


def show(folder, role) -> dict:
    data = _load(folder)
    items = _view(data, _role(role))
    out = {k: data.get(k) for k in ("title", "discipline", "approach", "created")} | {"items": items}
    if len(items) < len(data["items"]):
        out["note"] = "Some items are private to the student."  # say that they exist, not what they are
    return out


def _privacy(data, kind):
    """Accept "private": true/false as a plain way to set a note's visibility."""
    if "private" not in data:
        return data
    if kind != "note" or not isinstance(data["private"], bool):
        raise PhdriError("invalid_input", "'private' is for notes only, and must be true or false.", "Everything except a private note is visible to the supervisor.")
    return {**{k: v for k, v in data.items() if k != "private"}, "visibility": "private" if data["private"] else "shared"}


def add(folder, role, type, data) -> dict:
    if type not in set().union(*ADD.values()):
        raise PhdriError("invalid_input", f"Unknown item type '{type}'.", "Use: " + ", ".join(sorted(set().union(*ADD.values()))))
    if type not in ADD[_role(role)]:
        _deny(f"A {role} cannot add a {type}.")
    if not isinstance(data, dict):
        raise PhdriError("invalid_input", "Item data must be a JSON object.")
    if set(data) & FIXED:
        raise PhdriError("invalid_input", f"These fields are set automatically: {sorted(set(data) & FIXED)}")
    data = _privacy(data, type)
    if type == "issue" and data.get("category") not in ISSUES:
        raise PhdriError("invalid_input", "An issue needs a category.", "Use: " + ", ".join(ISSUES))
    if type == "milestone" and data.get("status") in ("approved", "revisions_requested"):
        _deny("A student cannot approve a milestone.", "Set it to submitted and ask the supervisor.")
    _date(data)
    p = _load(folder)
    n = p.get("next_id", len(p["items"]) + 1)
    item = {"id": f"{type[0].upper()}{n}", "type": type, "created": now(), "created_by": role, **DEFAULTS.get(type, {}), **data}
    p["items"].append(item)
    p["next_id"] = n + 1
    _save(folder, p, role, f"add {type}", item["id"], data)
    return item


def update(folder, role, id, data) -> dict:
    _role(role)
    if not isinstance(data, dict) or not data:
        raise PhdriError("invalid_input", "Give the fields to change as a JSON object.")
    p = _load(folder)
    item = next((i for i in _view(p, role) if i["id"] == id), None)
    if item is None:
        raise PhdriError("not_found", f"No item '{id}' is visible to the {role}.")
    if set(data) & FIXED:
        raise PhdriError("invalid_input", f"These fields cannot be changed: {sorted(set(data) & FIXED)}")
    data = _privacy(data, item["type"])
    kind, status = item["type"], data.get("status")
    if role == STUDENT:
        if kind == "milestone" and status in ("approved", "revisions_requested"):
            _deny("Only the supervisor can approve a milestone or ask for revisions.", "Set it to submitted.")
        if kind == "milestone" and item["status"] == "approved" and status is None:
            _deny("This milestone is approved. Reopen it by setting status to in_progress.")
        if kind == "feedback" and set(data) - {"status", "response"}:
            _deny("A student can respond to feedback and set its status, but cannot rewrite it.")
        if kind in ("meeting", "action") and item["created_by"] == SUPERVISOR and set(data) - {"status", "response"}:
            _deny(f"This {kind} was recorded by the supervisor; only its status and response can be changed.")
    else:
        if kind == "milestone":
            if set(data) - {"status", "comment"} or (status and status not in ("approved", "revisions_requested")):
                _deny("A supervisor can approve a milestone or request revisions, with a comment.")
            if status and item["status"] != "submitted":
                raise PhdriError("invalid_state", f"The milestone is '{item['status']}'; only a submitted milestone can be reviewed.")
        elif item["created_by"] != SUPERVISOR:
            _deny(f"A supervisor cannot edit the student's {kind}.", "Add feedback instead.")
    why = data.pop("why", None) if kind in VERSIONED else None
    _date(data)
    changed = {k: [item.get(k), v] for k, v in data.items() if item.get(k) != v}
    if kind in ("question", "method", "conclusion") and "text" in changed and not why:
        raise PhdriError("reason_required", f"Changing the wording of a {kind} needs a reason.", "Add \"why\" to the data. The earlier wording is kept in the history.")
    if kind in VERSIONED and changed:
        item.setdefault("history", []).append({"at": now(), "role": role, "changes": changed, **({"why": str(why)} if why else {})})
    item.update(data)
    if kind != "note":
        item["updated"] = now()
    _save(folder, p, role, f"update {kind}", id, data)
    return item


def history(folder, role, id=None) -> dict:
    """Earlier wording and status of questions, methods, datasets, chapters and conclusions."""
    items = [i for i in _view(_load(folder), _role(role)) if id in (None, i["id"])]
    if id and not items:
        raise PhdriError("not_found", f"No item '{id}' is visible to the {role}.")
    rows = [{"id": i["id"], "type": i["type"], "title": i.get("title") or i.get("text"), **h} for i in items for h in i.get("history", [])]
    return {"changes": sorted(rows, key=lambda r: r["at"]), "note": "Notes are left out on purpose, so that private text cannot return through its history. Changes made before version 2 have no old values."}


def share(folder, role, out) -> dict:
    """An encrypted copy of what the supervisor may see. Private notes are not in it at all."""
    if _role(role) != STUDENT:
        _deny("Only the student can share the record.")
    from . import secure

    data = _load(folder)
    seen = _view(data, SUPERVISOR)
    body = {"title": data["title"], "discipline": data.get("discipline"), "approach": data.get("approach"), "created": data["created"], "shared": now(), "items": seen}
    dst = secure.new_file(out)
    secure.write_encrypted(dst, json.dumps(clean(body), indent=2, ensure_ascii=False).encode("utf-8"), "supervisor-view.json")
    return {"file": str(dst), "items": len(seen), "left_out": len(data["items"]) - len(seen), "note": "Send the passphrase by another route than the file. The supervisor opens it with: secure decrypt."}


def report(folder, role, today=None) -> dict:
    data = _load(folder)
    items, day = _view(data, _role(role)), today or dt.date.today().isoformat()
    ms = [i for i in items if i["type"] == "milestone"]
    acts = [i for i in items if i["type"] == "action" and i["status"] == "open"]
    late = lambda i: bool(i.get("due")) and i["due"] < day
    done = [m for m in ms if m["status"] == "approved"]
    return clean({
        "title": data["title"], "as_of": day, "milestones": {s: sum(m["status"] == s for m in ms) for s in MILESTONE},
        "progress_pct": round(100 * len(done) / len(ms), 1) if ms else None,
        "overdue": [m for m in ms if late(m) and m["status"] not in ("approved", "submitted")] + [a for a in acts if late(a)],
        "awaiting_supervisor": [m for m in ms if m["status"] == "submitted"],
        "next": sorted([m for m in ms if m.get("due") and m["due"] >= day and m["status"] != "approved"], key=lambda m: m["due"])[:5],
        "open_actions": sorted(acts, key=lambda a: a.get("due") or "9999"), "open_feedback": [i for i in items if i["type"] == "feedback" and i["status"] == "open"],
        "recent_meetings": sorted([i for i in items if i["type"] == "meeting"], key=lambda i: i.get("date", ""), reverse=True)[:3],
        "note": "Progress is the share of approved milestones. It measures neither quality nor effort."})


def export(folder, role, out) -> dict:
    if _role(role) != STUDENT:
        _deny("Only the student can export the full record.")
    p = check_path(out, must_exist=False)
    if p.exists():
        raise PhdriError("would_overwrite", f"'{p.name}' already exists.", "Choose a new file name.")
    data = _load(folder)
    write_atomic(p, json.dumps(data, indent=2, ensure_ascii=False))
    return {"file": str(p), "items": len(data["items"]), "note": "The export includes private notes. Review it before sharing."}


def erase(folder, role, confirm) -> dict:
    if _role(role) != STUDENT:
        _deny("Only the student can erase the project record.")
    data = _load(folder)
    if confirm != data["title"]:
        raise PhdriError("not_confirmed", "Nothing was erased: the confirmation does not match the project title.", "Give the exact title. Export first if you need a copy.")
    base = store(folder).parent
    gone = [f.name for f in (base / "project.json", base / "workflow.json", base / "progress.jsonl") if f.exists()]
    for f in gone:
        (base / f).unlink()
    return {"erased": gone, "note": "Backups, cloud sync copies and exports are not affected."}


def manage(folder, role, action, **kw) -> dict:
    """Single entry point used by the MCP server."""
    fns = {"init": lambda: init(folder, **kw), "show": lambda: show(folder, role), "report": lambda: report(folder, role), "history": lambda: history(folder, role, **kw), "add": lambda: add(folder, role, **kw),
           "update": lambda: update(folder, role, **kw), "export": lambda: export(folder, role, **kw), "erase": lambda: erase(folder, role, **kw)}
    if action not in fns:
        raise PhdriError("invalid_input", f"Unknown action '{action}'.", "Use: " + ", ".join(fns))
    if action == "init" and role != STUDENT:
        _deny("The student creates the project.")
    try:
        return fns[action]()
    except TypeError as exc:
        raise PhdriError("invalid_input", f"{action}: {exc}") from exc
