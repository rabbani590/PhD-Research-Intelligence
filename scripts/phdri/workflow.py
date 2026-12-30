"""Workflow engine: plan the steps that fit a study, and record completion with evidence."""
from __future__ import annotations

import json
from pathlib import Path

from . import ROOT
from .common import PhdriError, check_path, now, read_json, sha256, validate, write_atomic

APPROACHES = ("quantitative", "qualitative", "mixed", "computational", "experimental", "interpretive", "theoretical")


def load_all() -> dict:
    import yaml

    out = {}
    for f in sorted((ROOT / "core" / "workflows").glob("*.yaml")):
        w = validate(yaml.safe_load(f.read_text(encoding="utf-8")), "workflow")
        made: set = set()
        for s in w["steps"]:
            loose = [r for r in s.get("requires", []) if r not in made]
            if loose:
                raise PhdriError("invalid_workflow", f"{f.name}: step '{s['id']}' needs {loose}, which no earlier step produces.")
            made |= set(s["produces"])
        out[w["id"]] = w
    return out


def list_workflows() -> list[dict]:
    return [{"id": w["id"], "title": w["title"], "description": w["description"], "steps": len(w["steps"])} for w in load_all().values()]


def plan(workflow_id, discipline=None, approach=None, human=None, folder=None) -> dict:
    """List the steps that apply, with a reason for each step left out."""
    ws = load_all()
    if workflow_id not in ws:
        raise PhdriError("unknown_workflow", f"No workflow '{workflow_id}'.", "Available: " + ", ".join(ws))
    if approach not in APPROACHES:
        raise PhdriError("invalid_input", f"Unknown approach '{approach}'.", "Use one of: " + ", ".join(APPROACHES))
    pack = None
    if discipline:
        from . import disciplines

        pack = disciplines.load_pack(discipline)
    steps, skipped = [], []
    for s in ws[workflow_id]["steps"]:
        cond, why = s.get("applies_when") or {}, None
        if cond.get("approach") and approach not in cond["approach"]:
            why = f"Not used for {approach} research."
        elif cond.get("human_or_animal") and human is False:
            why = "No human participants, personal data or animals, as stated by the researcher. Confirm this with the institution."
        (skipped.append({"id": s["id"], "title": s["title"], "reason": why}) if why else steps.append({k: v for k, v in s.items() if k != "applies_when"}))
    available = {p for s in steps for p in s["produces"]}
    for s in steps:
        s["requires"] = [r for r in s.get("requires", []) if r in available]
    out = {"workflow": workflow_id, "discipline": discipline, "approach": approach, "steps": steps, "skipped": skipped}
    if human is None and any(s["id"] == "ethics" for s in steps):
        out["question"] = "Does the study involve human participants, personal data or animals? The ethics step is kept until this is answered."
    if pack:
        out["discipline_overlay"] = {k: pack.get(k) for k in ("name", "evaluation_criteria", "do_not_impose", "quality_checklist") if pack.get(k)}
    if folder:
        base = check_path(Path(folder) / ".phd-research" / "workflow.json", must_exist=False)
        if base.exists():
            raise PhdriError("workflow_exists", "This project already follows a workflow.", "Use workflow status.")
        write_atomic(base, json.dumps({"plan": out, "completed": {}}, indent=2))
        out["saved_to"] = str(base)
    return out


def _state(folder):
    p = check_path(Path(folder) / ".phd-research" / "workflow.json", must_exist=False)
    if not p.exists():
        raise PhdriError("no_workflow", f"No workflow is saved in '{folder}'.", "Run: phd.py workflow plan ID --discipline D --approach A --save DIR")
    st = read_json(p)
    if not isinstance(st, dict) or not isinstance(st.get("plan"), dict) or not isinstance(st["plan"].get("steps"), list) or not isinstance(st.get("completed"), dict):
        raise PhdriError("invalid_input", "The saved workflow file is damaged.", "Restore a backup copy, or save the plan again.")
    return p, st


def status(folder) -> dict:
    _, st = _state(folder)
    steps, done = st["plan"]["steps"], st["completed"]
    have = {a for d in done.values() for a in d["artifacts"]}
    rows, ready = [], []
    for s in steps:
        waiting = [r for r in s["requires"] if r not in have]
        state = "done" if s["id"] in done else "blocked" if waiting else "ready"
        if state == "ready":
            ready.append(s["id"])
        rows.append({"id": s["id"], "title": s["title"], "skill": s["skill"], "state": state, "waiting_for": waiting, "gate": s.get("gate"), "optional": s.get("optional", False)})
    changed = [{"step": k, "artifact": n, "problem": "missing" if not Path(a["path"]).exists() else "changed since completion"}
               for k, d in done.items() for n, a in d["artifacts"].items() if a.get("path") and (not Path(a["path"]).exists() or sha256(a["path"]) != a["sha256"])]
    return {"workflow": st["plan"]["workflow"], "steps": rows, "ready": ready, "complete": all(r["state"] == "done" or r["optional"] for r in rows), "changed_artifacts": changed, "skipped": st["plan"]["skipped"]}


def complete(folder, step, artifacts: dict | None = None, confirmed_by: str | None = None) -> dict:
    p, st = _state(folder)
    s = next((x for x in st["plan"]["steps"] if x["id"] == step), None)
    if s is None:
        raise PhdriError("unknown_step", f"No step '{step}' in this plan.", "Steps: " + ", ".join(x["id"] for x in st["plan"]["steps"]))
    have = {a for d in st["completed"].values() for a in d["artifacts"]}
    waiting = [r for r in s["requires"] if r not in have]
    if waiting:
        raise PhdriError("prerequisite_missing", f"'{step}' needs {waiting} first.")
    artifacts = artifacts or {}
    extra = [a for a in artifacts if a not in s["produces"]]
    gone = [a for a in s["produces"] if a not in artifacts]
    if extra:
        raise PhdriError("invalid_input", f"Unexpected artifact(s): {extra}", f"This step produces: {s['produces']}")
    if s.get("gate") == "researcher" and not (confirmed_by or "").strip():
        raise PhdriError("confirmation_required", f"'{s['title']}' needs the researcher's own confirmation.", "Ask the researcher, then give their name with --confirmed-by.")
    if gone and s.get("gate") != "researcher":
        raise PhdriError("artifact_required", f"'{step}' must supply a file for {gone}." + (" A statement is not enough." if s.get("gate") == "document" else ""),
                         "Use --artifact name=path.")
    rec = {}
    for a, f in artifacts.items():
        q = check_path(f)
        if not q.is_file() or q.stat().st_size == 0:
            raise PhdriError("empty_file", f"'{q.name}' is not a file with content.")
        rec[a] = {"path": str(q), "sha256": sha256(q)}
    for a in gone:
        rec[a] = {"confirmed": True}
    st["completed"][step] = {"at": now(), "artifacts": rec, "confirmed_by": confirmed_by}
    write_atomic(p, json.dumps(st, indent=2))
    return {"completed": step, "ready": status(folder)["ready"], "note": "The file's presence was checked, not its content." if artifacts else "Confirmation recorded as stated."}
