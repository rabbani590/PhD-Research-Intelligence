"""Project dashboard: what the records say, and nothing else. A part without records is shown as 'not recorded'."""
from __future__ import annotations

import datetime as dt
import html
import json
from pathlib import Path

from . import project
from .common import PhdriError, check_path, clean, now, write_atomic

DONE = {"chapter": {"complete"}, "dataset": {"ready", "archived"}, "publication": {"accepted", "published"}, "question": {"answered"}}
QUIET_DAYS, SOON_DAYS, WAIT_DAYS = 60, 14, 21


def _days(a: str, b: str) -> int:
    return (dt.date.fromisoformat(b[:10]) - dt.date.fromisoformat(a[:10])).days


def _ago(a, b) -> str:
    n = _days(a, b)
    return f"{n} day" + ("" if n == 1 else "s")


def collect(folder, role, review=None, today=None) -> dict:
    """Gather the project record, workflow, review, reproducibility and laboratory records that exist in the folder."""
    day = today or dt.date.today().isoformat()
    try:
        dt.date.fromisoformat(day)
    except ValueError as exc:
        raise PhdriError("invalid_input", "today must be written YYYY-MM-DD.") from exc
    rep, shown = project.report(folder, role, day), project.show(folder, role)
    items, base = shown["items"], check_path(folder)
    by = lambda t: [i for i in items if i["type"] == t]
    name = lambda i: i.get("title") or i.get("text") or i["id"]
    when = lambda i: i.get("updated") or i["created"]
    alerts, unread = [], []

    def alert(level, text, ref=None):
        alerts.append({"level": level, "text": text, "item": ref})

    def part(fn, label):
        try:
            return fn()
        except PhdriError as exc:
            if exc.code not in ("no_workflow", "no_review", "no_record", "no_lab_record"):
                unread.append({"part": label, "problem": exc.message})
            return None

    for i in rep["overdue"]:
        alert("late", f"{name(i)} was due on {i['due']}, {_ago(i['due'], day)} ago.", i["id"])
    for m in rep["next"]:
        if _days(day, m["due"]) <= SOON_DAYS and m["status"] != "submitted":
            alert("soon", f"{name(m)} is due on {m['due']}.", m["id"])
    for m in rep["awaiting_supervisor"]:
        if _days(when(m), day) >= WAIT_DAYS:
            alert("waiting", f"{name(m)} has waited {_days(when(m), day)} days for the supervisor.", m["id"])
    for i in by("question"):
        if i["status"] == "needs_evidence":
            alert("evidence", f"This question needs more evidence: {name(i)}", i["id"])
    for i in by("chapter") + by("dataset"):
        if i["status"] not in DONE[i["type"]] | {"not_started", "planned"} and _days(when(i), day) >= QUIET_DAYS:
            alert("quiet", f"{name(i)} ({i['type']}, {i['status'].replace('_', ' ')}) has had no recorded change for {_days(when(i), day)} days.", i["id"])
    for i in by("issue"):
        if i["status"] == "open":
            alert("quality", f"Open quality issue, {str(i.get('category')).replace('_', ' ')}: {name(i)}", i["id"])

    from . import workflow

    wf = part(lambda: workflow.status(folder), "workflow")
    stage = None
    if wf:
        steps = wf["steps"]
        ready = [s["title"] for s in steps if s["state"] == "ready"]
        wf = {"name": wf["workflow"], "done": sum(s["state"] == "done" for s in steps), "steps": len(steps), "ready": ready, "changed": wf["changed_artifacts"], "list": [{"title": s["title"], "state": s["state"]} for s in steps]}
        stage = ready[0] if ready else "All steps recorded as done" if wf["done"] == wf["steps"] else None
        for c in wf["changed"]:
            alert("changed", f"The file for '{c['step']}' ({c['artifact']}) is {c['problem']}.")
    source = "workflow" if stage else None
    if not stage:
        doing = [m for m in by("milestone") if m["status"] in ("in_progress", "submitted", "revisions_requested")]
        if doing:
            stage, source = name(min(doing, key=lambda m: m.get("due") or "9999")), "milestone in progress"

    lit = None
    spot = Path(review) if review else base if (base / "review.json").exists() else next((d for d in sorted(base.iterdir()) if d.is_dir() and not d.is_symlink() and (d / "review.json").exists()), None)
    if spot:
        from . import sysreview

        r = part(lambda: sysreview.status(spot), "literature review")
        if r:
            o = r["still_open"]
            lit = {"question": r["question"], "records": r["records"], "after_duplicates": r["after_duplicates"], "included_studies": r["included_studies"], "searches": len(r["searches"]), "still_open": o, "last_search": max((s.get("date") or "" for s in r["searches"]), default="") or None}
            if not r["history_intact"]:
                alert("changed", "The systematic review record was edited outside the tool.")
            if lit["last_search"] and _days(lit["last_search"], day) > 365:
                alert("evidence", f"The last recorded literature search is from {lit['last_search']}, more than a year ago.")

    runs = None
    if (base / ".phd-research" / "repro.json").exists():
        from . import repro

        v = part(lambda: repro.verify(folder), "reproducibility")
        s = part(lambda: repro.show(folder), "reproducibility")
        if v and s:
            runs = {"datasets": len(s["datasets"]), "runs": len(s["runs"]), "repeated": sum(bool(r["last_repeat"]) for r in s["runs"]), "files": v["files"], "unchanged": v["unchanged"]}
            for p in v["problems"]:
                alert("changed", f"{p['path']} is {'missing' if p['state'] == 'missing' else 'different from its recorded version'}.", p["recorded_in"])
    bench = None
    if (base / ".phd-research" / "lab.jsonl").exists():
        from . import lab

        s = part(lambda: lab.status(folder, day), "laboratory")
        if s:
            bench = {"experiments": len(s["experiments"]), "open_deviations": len(s["open_deviations"]), "calibration_attention": s["calibration_attention"]}
            for q in s["calibration_attention"]:
                alert("late", f"Equipment {q} needs calibration or a check.", q)

    spot = next((d for d in [base, *sorted(base.iterdir())] if d.is_dir() and not d.is_symlink() and (d / "defence.json").is_file()), None)
    hard = None
    if spot and role == "student":  # the student decides who sees the weak points of a draft
        from . import defence

        s = part(lambda: defence.status(spot), "defence")
        if s:
            u = s["unresolved"]
            hard = {"title": s["title"], "kind": s["kind"], "round": s["round"], "challenges": s["challenges"], "resolved": s["by_state"]["resolved"], "unresolved": {k: len(v) for k, v in u.items()}, "not_reviewed_yet": s["not_reviewed_yet"]}
            if u["critical"]:
                alert("quality", f"{len(u['critical'])} critical challenge{'s' if len(u['critical']) > 1 else ''} from {'the rehearsal review' if s['kind'] == 'peer_review' else 'Defence Mode'} {'are' if len(u['critical']) > 1 else 'is'} unresolved.", u["critical"][0])
    gaps = None
    if (base / "gaps.json").is_file():
        from .common import read_json

        def grades():
            r = read_json(base / "gaps.json")
            try:
                n = [g["confidence"]["level"] for g in r["gaps"]]
                return {"as_of": r["as_of"], "gaps": len(n), "by_grade": {k: n.count(k) for k in ("strong", "moderate", "weak", "unsupported")}, "last_search": r["coverage"].get("last_search")}
            except (KeyError, TypeError, AttributeError) as exc:
                raise PhdriError("bad_format", "gaps.json is not a saved result of gap analyse.") from exc

        gaps = part(grades, "research gaps")

    def tally(t):
        xs = by(t)
        return {"recorded": len(xs), "done": sum(i["status"] in DONE[t] for i in xs), "items": [{"id": i["id"], "title": name(i), "status": i["status"], "updated": when(i)[:10], "due": i.get("due")} for i in xs]} if xs else None

    ms = by("milestone")
    order = {k: n for n, k in enumerate(("late", "changed", "quality", "evidence", "waiting", "soon", "quiet"))}
    return clean({
        "title": shown["title"], "discipline": shown.get("discipline"), "approach": shown.get("approach"), "as_of": day, "role": role, "stage": {"text": stage, "from": source} if stage else None,
        "milestones": {"recorded": len(ms), "approved": rep["milestones"]["approved"], "items": [{"id": m["id"], "title": name(m), "status": m["status"], "due": m.get("due")} for m in sorted(ms, key=lambda m: m.get("due") or "9999")]} if ms else None,
        "chapters": tally("chapter"), "datasets": tally("dataset"), "publications": tally("publication"), "questions": tally("question"), "literature": lit, "workflow": wf, "reproducibility": runs, "laboratory": bench, "defence": hard, "gaps": gaps, "progress": progress(folder),
        "feedback": {"open": len(rep["open_feedback"]), "items": [{"id": f["id"], "title": f["text"], "status": f["status"], "about": f.get("about")} for f in by("feedback")]} if by("feedback") else None,
        "actions": [{"id": a["id"], "title": name(a), "owner": a.get("owner"), "due": a.get("due"), "status": a["status"]} for a in rep["open_actions"]], "alerts": sorted(alerts, key=lambda a: order[a["level"]]), "could_not_read": unread,
        "hidden_items": "note" in shown, "note": "Every figure is counted from the records in the project folder. Parts without records say so. Counts measure neither quality nor effort."})


def _log(folder) -> Path:
    return check_path(Path(folder) / ".phd-research" / "progress.jsonl", must_exist=False)


def progress(folder) -> list[dict]:
    """Earlier days on which the counts were kept, oldest first."""
    p, out = _log(folder), {}
    if p.is_file():
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                dt.date.fromisoformat(r["date"])
                out[r["date"]] = {"date": r["date"], **{k: r.get(k) for k in KEPT}}
            except (ValueError, KeyError, TypeError, AttributeError):
                continue  # a damaged line must not hide the others
    return [out[k] for k in sorted(out)]


KEPT = {"milestones approved": ("milestones", "approved"), "chapters complete": ("chapters", "done"), "datasets ready": ("datasets", "done"), "publications accepted": ("publications", "done"),
        "studies included": ("literature", "included_studies"), "open feedback": ("feedback", "open")}


def keep(folder, review=None, today=None) -> dict:
    """Keep today's counts, so that later dashboards can show change. Only what the supervisor may see is counted."""
    d = collect(folder, "supervisor", review, today)
    row = {"date": d["as_of"]}
    for k, (part, field) in KEPT.items():
        row[k] = d[part][field] if d[part] else None
    rows = [r for r in d["progress"] if r["date"] != row["date"]] + [row]
    write_atomic(_log(folder), "".join(json.dumps(r) + "\n" for r in sorted(rows, key=lambda r: r["date"])))
    return {"kept": row, "days": len(rows)}


LABEL = {"late": "Overdue", "changed": "Changed file", "quality": "Quality", "evidence": "Evidence", "waiting": "Waiting", "soon": "Due soon", "quiet": "No activity"}
CSS = """:root{color-scheme:light dark;--bg:#fff;--ink:#191919;--soft:#666;--line:#ddd;--panel:#f6f6f6;--bar:#257de0;--track:#d9e6f7;--bad:#b3261e}
@media(prefers-color-scheme:dark){:root{--bg:#191919;--ink:#efefef;--soft:#a8a8a8;--line:#3d3d3d;--panel:#242424;--bar:#4a9bf0;--track:#2c3e55;--bad:#f2857d}}
*{box-sizing:border-box}body{margin:0 auto;max-width:1080px;padding:28px 20px 60px;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,sans-serif}
h1{font-size:24px;line-height:1.25;margin:0 0 4px;text-wrap:balance}h2{font-size:17px;margin:34px 0 10px}p{margin:0 0 8px}.soft,small{color:var(--soft)}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:12px;margin-top:20px}.tile{background:var(--panel);border-radius:8px;padding:14px 16px}.tile b{display:block;font-size:26px;line-height:1.2;margin:2px 0}.tile b.none{font-size:15px;font-weight:400;color:var(--soft);line-height:2.1}
.meter{height:6px;border-radius:3px;background:var(--track);margin:8px 0 4px;overflow:hidden}.meter i{display:block;height:100%;background:var(--bar)}
ul.alerts{list-style:none;margin:0;padding:0}.alerts li{display:grid;grid-template-columns:110px 1fr;gap:12px;padding:9px 0;border-top:1px solid var(--line)}.alerts li span:first-child{font-weight:600}.late{color:var(--bad)}
.bar{display:flex;flex-wrap:wrap;gap:10px;margin:0 0 6px}input,select{font:inherit;color:inherit;background:var(--bg);border:1px solid var(--line);border-radius:6px;padding:6px 10px;max-width:100%}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:8px 14px 8px 0;border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--soft);font-weight:500;font-size:13px}td:first-child{min-width:220px;overflow-wrap:anywhere}td.n{white-space:nowrap;font-variant-numeric:tabular-nums}tr[hidden]{display:none}
footer{margin-top:36px;color:var(--soft);font-size:13px;max-width:75ch}@media(max-width:560px){.alerts li{grid-template-columns:1fr;gap:0}}"""
JS = """const q=document.getElementById('q'),k=document.getElementById('k'),s=document.getElementById('s'),rows=[...document.querySelectorAll('#all tbody tr')],none=document.getElementById('none');
function f(){const t=q.value.trim().toLowerCase();let n=0;rows.forEach(r=>{const ok=(!t||r.textContent.toLowerCase().includes(t))&&(!k.value||r.dataset.k===k.value)&&(!s.value||r.dataset.s===s.value);r.hidden=!ok;n+=ok});none.hidden=n>0}
[q,k,s].forEach(e=>e.addEventListener('input',f));"""


def page(d: dict) -> str:
    e = lambda v: html.escape(str(v), quote=True)
    say = lambda v: e(str(v).replace("_", " "))

    def tile(label, x, noun, done="done"):
        if not x:
            return f'<div class="tile">{label}<b class="none">Not recorded</b></div>'
        n, k = x["recorded"], x.get("approved", x.get("done"))
        return f'<div class="tile">{label}<b>{k} of {n}</b><div class="meter"><i style="width:{100 * k / n:.1f}%"></i></div><small>{noun} {done}</small></div>'

    lit, L = d["literature"], []
    L += [tile("Milestones", d["milestones"], "milestones", "approved"), tile("Thesis chapters", d["chapters"], "chapters", "complete"), tile("Datasets", d["datasets"], "datasets", "ready"), tile("Publications", d["publications"], "publications", "accepted or published")]
    L.append(f'<div class="tile">Studies in the review<b>{lit["included_studies"]}</b><small>from {lit["records"]} records found</small></div>' if lit else '<div class="tile">Studies in the review<b class="none">Not recorded</b></div>')
    al = "".join(f'<li><span{" class=late" if a["level"] == "late" else ""}>{LABEL[a["level"]]}</span><span>{e(a["text"])}</span></li>' for a in d["alerts"])
    kinds = [("milestones", "Milestone"), ("chapters", "Chapter"), ("datasets", "Dataset"), ("publications", "Publication"), ("questions", "Research question"), ("feedback", "Supervisor feedback")]
    rows = [(lab, x) for key, lab in kinds if d[key] for x in d[key]["items"]] + [("Action", a) for a in d["actions"]]
    tr = "".join(f'<tr data-k="{e(lab)}" data-s="{e(x["status"])}"><td>{e(x["title"])}</td><td class="n">{lab}</td><td class="n">{say(x["status"])}</td><td class="n">{e(x.get("due") or "")}</td></tr>' for lab, x in rows)
    opt = lambda vs, all_: f'<option value="">{all_}</option>' + "".join(f'<option value="{e(v)}">{say(v)}</option>' for v in vs)
    other = []
    if lit:
        o = lit["still_open"]
        left = [f"{v if not isinstance(v, (list, dict)) else len(v)} {k.replace('_', ' ')}" for k, v in o.items() if v] if isinstance(o, dict) else []
        other.append(("Literature review", f'{lit["searches"]} searches, {lit["records"]} records, {lit["after_duplicates"]} after duplicates were removed, {lit["included_studies"]} studies included. Last search: {lit["last_search"] or "date not recorded"}.' + (f' Still open: {", ".join(left)}.' if left else "")))
    if d["workflow"]:
        w = d["workflow"]
        other.append(("Workflow", f'{w["done"]} of {w["steps"]} steps of "{w["name"]}" are recorded as done.' + (f' Ready to start: {", ".join(w["ready"][:4])}.' if w["ready"] else "")))
    if d["reproducibility"]:
        r = d["reproducibility"]
        other.append(("Reproducibility", f'{r["runs"]} analysis runs recorded, {r["repeated"]} of them repeated. {r["unchanged"]} of {r["files"]} recorded files are unchanged.'))
    if d["laboratory"]:
        b = d["laboratory"]
        other.append(("Laboratory", f'{b["experiments"]} experiments, {b["open_deviations"]} open deviations, {len(b["calibration_attention"])} instruments that need attention.'))
    if d["defence"]:
        h = d["defence"]
        u = h["unresolved"]
        other.append(("Rehearsal review" if h["kind"] == "peer_review" else "Defence Mode", f'{h["title"]}, round {h["round"]}: {h["challenges"]} challenges, {h["resolved"]} resolved. Unresolved: {u["critical"]} critical, {u["major"]} major, {u["minor"]} minor.' + (f' Not reviewed: {", ".join(h["not_reviewed_yet"])}.' if h["not_reviewed_yet"] else "")))
    if d["gaps"]:
        g = d["gaps"]
        other.append(("Research gaps", f'{g["gaps"]} possible gaps on {g["as_of"]}. Evidence: ' + ", ".join(f"{v} {k}" for k, v in g["by_grade"].items() if v) + f'. Last search: {g["last_search"] or "not recorded"}. A grade describes the record behind a gap, not its novelty.'))
    past = ""
    if len(d["progress"]) > 1:
        cols = [k for k in KEPT if any(r[k] is not None for r in d["progress"])]
        cell = lambda v: "" if v is None else e(v)
        past = '<h2>Progress over time</h2><div class="scroll"><table><thead><tr><th>Date</th>' + "".join(f"<th>{k.capitalize()}</th>" for k in cols) + "</tr></thead><tbody>" + "".join(f'<tr><td class="n">{e(r["date"])}</td>' + "".join(f'<td class="n">{cell(r[k])}</td>' for k in cols) + "</tr>" for r in d["progress"][-24:][::-1]) + "</tbody></table></div>"
    other += [(say(u["part"]).capitalize(), f'Could not be read: {u["problem"]}') for u in d["could_not_read"]]
    sub = ", ".join(say(x) for x in (d["discipline"], d["approach"]) if x)
    stage = f'Current stage: <strong>{e(d["stage"]["text"])}</strong> <small>(from the {e(d["stage"]["from"])})</small>' if d["stage"] else "Current stage: not recorded"
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'">'
            f'<title>{e(d["title"])}</title><style>{CSS}</style></head><body><h1>{e(d["title"])}</h1><p class="soft">{sub + ". " if sub else ""}{d["role"].capitalize()} view, {d["as_of"]}</p><p>{stage}</p>'
            f'<div class="tiles">{"".join(L)}</div><h2>Needs attention</h2>' + (f'<ul class="alerts">{al}</ul>' if al else '<p class="soft">Nothing in the records needs attention today.</p>') +
            '<h2>All items</h2>' + (f'<div class="bar"><input id="q" type="search" placeholder="Search" aria-label="Search items"><select id="k" aria-label="Type">{opt(list(dict.fromkeys(r[0] for r in rows)), "All types")}</select><select id="s" aria-label="Status">{opt(sorted({r[1]["status"] for r in rows}), "Every status")}</select></div>'
            f'<div class="scroll"><table id="all"><thead><tr><th>Item</th><th>Type</th><th>Status</th><th>Due</th></tr></thead><tbody>{tr}</tbody></table></div><p id="none" class="soft" hidden>No item fits these filters.</p>' if rows else '<p class="soft">No milestones, chapters, datasets or publications are recorded yet.</p>') +
            past + "".join(f"<h2>{t}</h2><p>{e(x)}</p>" for t, x in other) +
            f'<footer>{e(d["note"])}{" Some items are private to the student and are not shown." if d["hidden_items"] else ""} Built {now()[:16].replace("T", " ")} UTC. This page does not update itself; build it again after changes.</footer>' + (f"<script>{JS}</script>" if rows else "") + "</body></html>")


def write(d: dict, out) -> dict:
    p = check_path(out, must_exist=False)
    if p.suffix.lower() not in (".html", ".htm"):
        raise PhdriError("bad_format", "The dashboard is written as .html.")
    if p.exists() and "Built " not in p.read_text(encoding="utf-8", errors="ignore")[-1500:]:
        raise PhdriError("would_overwrite", f"'{p.name}' exists and is not a dashboard.", "Choose another name.")
    write_atomic(p, page(d))
    return {"file": str(p), "alerts": len(d["alerts"]), "not_recorded": [k for k in ("milestones", "chapters", "datasets", "publications", "literature", "workflow", "reproducibility") if not d[k]], "private_items_hidden": d["hidden_items"]}
