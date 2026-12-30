"""Evaluate a research output on eight dimensions. Program findings and people's ratings are kept apart, and no result is ever called verified."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .common import PhdriError, check_path, clean, now, read_json, sha256, validate, write_atomic
from .writer import cell, table, write

DIMENSIONS = {"academic_accuracy": "Academic accuracy", "evidence_quality": "Evidence quality", "methodological_correctness": "Methodological correctness", "citation_reliability": "Citation reliability",
              "logical_consistency": "Logical consistency", "reproducibility": "Reproducibility", "ethical_compliance": "Ethical compliance", "clarity": "Clarity"}
ANCHORS = {5: "no fault found by a reader who looked for one", 4: "small faults that change nothing", 3: "faults that need repair, main point stands", 2: "a main point is in doubt", 1: "wrong, invented or misleading"}
NOTE = "Program checks find patterns, not truth. A dimension without a person's rating is open. Clear writing raises only the score for clarity."


def _file(folder) -> Path:
    return check_path(Path(folder) / "quality.json", must_exist=False)


def _load(folder) -> dict:
    p = _file(folder)
    if not p.is_file():
        raise PhdriError("no_evaluation", f"No evaluation in '{folder}'.", "Run: quality start")
    d = read_json(p)
    if not isinstance(d, dict) or not isinstance(d.get("automatic"), dict) or not isinstance(d.get("ratings"), list):
        raise PhdriError("bad_format", "quality.json is damaged or is not an evaluation.")
    return d


def start(folder, file, refs=None, evidence=None, empirical=True) -> dict:
    from . import integrity, reported, thesis
    from .documents import load

    if _file(folder).exists():
        raise PhdriError("would_overwrite", "An evaluation already exists here.", "Use a new folder for a new version of the output.")
    f = check_path(file)
    doc = load(f)
    text = "\n".join(p["text"] for p in doc["pages"])
    if len(text.split()) < 20:
        raise PhdriError("no_text", "There is too little text to evaluate.")
    auto = {k: {"findings": [], "checked": []} for k in DIMENSIONS}

    def put(k, what, rows):
        auto[k]["checked"].append(what)
        auto[k]["findings"] += [r for r in rows if r]

    rep = reported.check_text([{"page": p["page"], "text": p["text"]} for p in doc["pages"]])
    put("academic_accuracy", f"{rep.get('checked', 0)} reported statistics recalculated", [{"text": r["written"], "why": r["why"], "weight": "high"} for r in rep["problems"]])
    over = integrity.overclaim_flags(text)
    put("evidence_quality", "claims of novelty, proof and approval without support", [{"text": o["excerpt"], "why": f"{o['kind']}. {o['fix']}", "weight": "high" if "approval" in o["kind"] else "medium"} for o in over if "approval" not in o["kind"]])
    put("ethical_compliance", "approval named without a reference", [{"text": o["excerpt"], "why": o["fix"], "weight": "high"} for o in over if "approval" in o["kind"]])
    people = re.search(r"\b(participants?|respondents?|patients?|interview(?:s|ed|ees?)|students?|children|volunteers?)\b", text, re.I)
    put("ethical_compliance", "ethics and consent mentioned where people take part", [{"text": people[0], "why": "People take part, and no words on ethics review or consent were found.", "weight": "high"}] if people and not re.search(r"ethic|consent|institutional review|\bIRB\b", text, re.I) else [])
    th = thesis.check([f])["findings"]
    put("logical_consistency", "numbering, cross-references, sample sizes, questions traced to results", [{"text": x["message"], "why": x["check"].replace("_", " "), "weight": "high" if x["check"] in ("sample_size", "alignment") and x["severity"] != "info" else "low"} for x in th if x["check"] in ("sample_size", "alignment", "cross_reference", "numbering") and x["severity"] != "info"])
    put("clarity", "unfinished text, undefined abbreviations, very long sentences", [{"text": x["message"], "why": x["check"].replace("_", " "), "weight": "high" if x["check"] == "placeholder" else "low"} for x in th if x["check"] in ("placeholder", "acronyms", "spelling") and x["severity"] != "info"]
        + [{"text": s[:160], "why": f"{len(s.split())} words in one sentence", "weight": "low"} for s in re.split(r"(?<=[.!?])\s+", text) if len(s.split()) > 50][:5])
    if empirical:
        need = {"methodological_correctness": (("how cases, sources or materials were chosen", r"\bsampl|recruit|select|inclusion|criteria"), ("limitations", r"\blimitation|caution|may not (?:hold|generali|apply)")), "reproducibility": (("where the data are", r"data (?:are|is|and|availab)|repositor|available (?:from|on|at)"), ("which software or procedure", r"\bsoftware\b|version \d|\bR \(|\bPython\b|SPSS|Stata|NVivo|MATLAB|procedure|protocol"))}
        for k, xs in need.items():
            put(k, "usual parts of a study report", [{"text": n, "why": "Not found by its usual words. Look for another wording.", "weight": "medium"} for n, rx in xs if not re.search(rx, text, re.I)])
    if refs:
        from .citations import check_citations, load_references

        c = check_citations(text, load_references(refs))
        put("citation_reliability", f"{c['citations_found']} citations against {c['references']} references", [{"text": x["citation"], "why": x["problem"], "weight": "high"} for x in c["missing_from_list"] + c["year_mismatches"]] + [{"text": str(x), "why": "listed and not cited", "weight": "low"} for x in c["not_cited"][:15]])
    if evidence:
        from .evidence import coverage, status

        s = coverage(evidence, [f])
        put("evidence_quality", f"{s['checkable_sentences']} checkable sentences against the evidence record", [{"text": x["sentence"], "why": x["standing"].replace("_", " "), "weight": "high" if x["standing"] == "contradicted" else "medium"} for x in s["sentences"][:30]])
        put("citation_reliability", "sources and quotations of the evidence record", [{"text": p.get("claim") or p.get("source"), "why": p["problem"], "weight": "high"} for p in status(evidence)["problems"][:15]])
    d = {"file": str(f), "sha256": sha256(f), "started": now(), "injection_flags": doc["injection_flags"], "automatic": auto, "ratings": []}
    write_atomic(_file(folder), json.dumps(clean(d), indent=1, ensure_ascii=False))
    return show(folder)


def rate(folder, data) -> dict:
    """Add one reader's ratings. A quotation given as proof has to be in the output."""
    from .defence import _flat
    from .documents import full_text, load

    validate(data, "quality-rating")
    d = _load(folder)
    f = check_path(d["file"])
    if sha256(f) != d["sha256"]:
        raise PhdriError("file_changed", "The output has changed since the evaluation began.", "Start a new evaluation for the new version.")
    if data["role"] != "ai" and re.fullmatch(r"\W*(claude|ai|an? ai|assistant|model|chatgpt|gpt\S*)\W*", data["by"].strip(), re.I):
        raise PhdriError("person_needed", "An AI rates with the role 'ai'.")
    text = _flat(full_text(load(f)))
    bad = [k for k, r in data["ratings"].items() if r.get("quote") and _flat(r["quote"]) not in text]
    if bad:
        raise PhdriError("quotation_not_found", "These words are not in the output: " + ", ".join(bad) + ".")
    d["ratings"].append({**data, "at": now()})
    write_atomic(_file(folder), json.dumps(clean(d), indent=1, ensure_ascii=False))
    return show(folder)


def show(folder) -> dict:
    d = _load(folder)
    rows = []
    for k, name in DIMENSIONS.items():
        a = d["automatic"][k]
        rs = [{"by": r["by"], "role": r["role"], "score": r["ratings"][k]["score"], "reason": r["ratings"][k]["reason"]} for r in d["ratings"] if k in r["ratings"]]
        human = [r["score"] for r in rs if r["role"] != "ai" and r["score"] is not None]
        ai = [r["score"] for r in rs if r["role"] == "ai" and r["score"] is not None]
        high = sum(x["weight"] == "high" for x in a["findings"])
        rows.append({"dimension": k, "name": name, "program_findings": len(a["findings"]), "heavy_findings": high, "checked_by_program": a["checked"], "people_scores": human, "ai_scores": ai, "lowest_person_score": min(human) if human else None, "disagreement": bool(human) and max(human) - min(human) >= 2,
                     "conflict": "A person gave 4 or more although the program found heavy faults. Look again." if human and max(human) >= 4 and high else None, "state": "rated_by_person" if human else "rated_by_ai_only" if ai else "open", "findings": a["findings"], "ratings": rs})
    open_ = [r["dimension"] for r in rows if r["state"] != "rated_by_person"]
    low = [r["dimension"] for r in rows if r["lowest_person_score"] is not None and r["lowest_person_score"] <= 2]
    heavy = [r["dimension"] for r in rows if r["heavy_findings"]]
    outcome = "problems_found" if low or heavy else "not_fully_evaluated" if open_ else "no_problem_found_by_these_readers"
    return clean({"file": d["file"], "outcome": outcome, "verified": False, "dimensions": rows, "open": open_, "injection_flags": d["injection_flags"], "scale": ANCHORS, "note": NOTE})


def report(folder, out) -> dict:
    s = show(folder)
    L = [f"# Quality evaluation: {cell(Path(s['file']).name)}", "", f"Outcome: **{s['outcome'].replace('_', ' ')}**. {NOTE}", "", "## Overview", ""]
    L += table([{"dimension": r["name"], "program": f"{r['program_findings']} ({r['heavy_findings']} heavy)", "people": ", ".join(map(str, r["people_scores"])) or "open", "ai": ", ".join(map(str, r["ai_scores"])) or "none"} for r in s["dimensions"]], {"dimension": "Dimension", "program": "Program findings", "people": "Scores by people (1 to 5)", "ai": "Scores by an AI"})
    for r in s["dimensions"]:
        L += [f"## {r['name']}", "", "Checked by program: " + ("; ".join(r["checked_by_program"]) or "nothing") + ".", ""]
        L += [f"- {cell(x['text'])}: {cell(x['why'])} ({x['weight']})" for x in r["findings"][:25]] + [f"- {cell(x['by'])} ({x['role'].replace('_', ' ')}): {x['score'] if x['score'] is not None else 'cannot judge'}. {cell(x['reason'])}" for x in r["ratings"]] + [""]
        L += [r["conflict"], ""] if r["conflict"] else []
        L += ["Readers differ by two points or more. Talk about it before using the score.", ""] if r["disagreement"] else []
    L += ["## Scale", ""] + [f"- {k}: {v}" for k, v in s["scale"].items()]
    return {**write(L, out), "outcome": s["outcome"], "open": s["open"]}
