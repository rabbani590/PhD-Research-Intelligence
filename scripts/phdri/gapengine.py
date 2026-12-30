"""Research gap evidence engine: compare coded studies, propose gaps, and show what supports and what weakens each one.

An empty place in the evidence is a question. It becomes a supported gap only when papers point to it and a search aimed at it finds nothing.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from .common import PhdriError, check_path, clean, norm_text, now, validate, write_atomic

DIMENSIONS = {"method": "methodological", "population": "population", "setting": "setting", "theory": "theoretical", "data": "data", "application": "application"}
GRADES = ("unsupported", "weak", "moderate", "strong")
_WEAK = {  # limitations that papers report about themselves -> kind of gap, name, and what would answer it
    "small samples": ("methodological", r"small(?:er)? (?:\w+ )?sample|sample (?:size )?(?:was|is|were) (?:\w+ )?(?:small|limited)|limited (?:sample|number of participants)|underpowered|low statistical power", "a larger, planned sample"),
    "cross-sectional designs": ("methodological", r"cross-sectional|longitudinal (?:stud|research|data|design)|causal(?:ity| inference| relationship)", "repeated measurement or an experimental comparison"),
    "self-reported measures": ("methodological", r"self-?report|social desirability|common method", "observed, recorded or independent measures"),
    "absence of a comparison group": ("methodological", r"(?:no|without a?|lack(?:ed|s|ing)?(?: of)? an?) (?:control|comparison) (?:group|arm|condition)", "a comparison group"),
    "short follow-up": ("methodological", r"short(?:er)? (?:follow-?up|duration|time ?frame)|long-?term (?:effect|outcome|follow)", "longer follow-up"),
    "narrow participants": ("population", r"generali[sz](?:e|ed|ing|able|ability)|homogen\w+ (?:sample|population)|convenience sampl|(?:only|mainly|mostly|predominantly) (?:\w+ )?(?:women|men|female|male|students|undergraduates|white)|other populations?|diverse (?:sample|population|participants)", "participants who were left out so far"),
    "single settings": ("setting", r"(?:single|one|1) (?:cent(?:re|er)|site|hospital|school|university|country|region|city|institution|company|organi[sz]ation)|other (?:countries|regions|contexts|settings|cultures)|cross-cultural", "other places or several sites"),
    "undeveloped theory": ("theoretical", r"theor(?:y|etical)[^.]{0,60}(?:lack|need|underdeveloped|limited|further)|(?:lack|need|further|limited)[^.]{0,60}theor(?:y|etical)|mechanisms? (?:\w+ ){0,3}(?:unclear|unknown|not understood|remain)", "a test or development of the explanation"),
    "limited data": ("data", r"(?:data ?sets?|corpus|corpora|benchmark|data)[^.]{0,50}(?:limited|unavailable|scarce|lack|outdated|imbalanced?|not available)|(?:lack|scarcity|absence) of (?:\w+ ){0,3}(?:data|corpus|corpora|benchmarks?)", "new, open or better documented data"),
    "untested in practice": ("application", r"real-?world|in practice|clinical practice|practical (?:implementation|deployment|application)|deploy(?:ed|ment)", "a trial of the approach where it would be used"),
}
_FUTURE = re.compile(r"future (?:work|research|studies|investigations?)|further (?:work|research|stud(?:y|ies)|investigation)|remains? (?:unclear|unknown|open|to be)|more research", re.I)
_AIM = re.compile(r"\b(?:aims?|aimed|objectives?|purpose|goals?|seeks?|sought|investigates?|investigated|examines?|examined|explores?|explored|we ask|research questions?)\b", re.I)
_THEORY = re.compile(r"\b((?:[A-Z][\w-]+(?:[ -](?:of|and|the|[a-z]+))? ?){1,4}?(?:Theory|Model|Framework))\b|\b((?:[a-z]+[- ]){1,3}theory)\b")
_UP = re.compile(r"\b(?:increas\w+|improv\w+|higher|greater|enhanc\w+|rais\w+|positive(?:ly)?|more likely|benefi\w+|gain\w*)\b", re.I)
_DOWN = re.compile(r"\b(?:decreas\w+|reduc\w+|lower\w*|worse\w*|declin\w+|negative(?:ly)?|less likely|harm\w*|impair\w+|fell)\b", re.I)
_NONE = re.compile(r"\bno (?:\w+ ){0,3}(?:effect|difference|association|relationship|evidence|improvement|change)|not (?:\w+ )?significant|did not (?:\w+ )?(?:differ|improve|increase|reduce|affect|change)", re.I)
_STOP = set("the a an of in on for to and or with by from at as is are was were be been that this these those it its we our they their than then not no had has have did does do can could may might will would "
            "study studies paper results result found finding findings showed shows show significant significantly between among group groups participants effect effects increased decreased improved reduced higher lower compared using used both all more less".split())


def _vals(s, d) -> list[str]:
    v = s.get(d)
    return [x.strip() for x in (v if isinstance(v, list) else [v]) if isinstance(x, str) and x.strip()]


def _direction(text):
    """A first guess at the direction of a finding. It is a prompt for the reader, never evidence."""
    if _NONE.search(text):
        return "none"
    up, down = bool(_UP.search(text)), bool(_DOWN.search(text))
    return "mixed" if up and down else "positive" if up else "negative" if down else None


def extract(folder, out=None) -> dict:
    """Draft a coding sheet from a folder of papers: aims, findings, limitations and calls for further work, each with its page."""
    from . import papers
    from .documents import SUPPORTED, load

    d = check_path(folder)
    if not d.is_dir():
        raise PhdriError("not_a_folder", f"'{d}' is not a folder.")
    studies, failures, seen = [], [], {}
    for f in sorted(x for x in d.iterdir() if x.suffix.lower() in SUPPORTED - {".csv", ".tsv", ".xlsx"} and not x.name.startswith((".", "~$"))):
        try:
            r = papers.analyse(f)
            doc = load(f)
        except PhdriError as exc:
            failures.append({"file": f.name, **exc.as_dict()})
            continue
        if r["sha256"] in seen:
            failures.append({"file": f.name, "code": "duplicate_file", "message": f"Identical to {seen[r['sha256']]}.", "hint": ""})
            continue
        seen[r["sha256"]] = f.name
        secs = papers.sections(doc)
        body = [k for k in secs if k != "references"]
        front = " ".join(l for _, l in secs["front"]) + " " + str(doc["metadata"].get("CreationDate") or "")[:6]
        yr = re.search(r"(?:published|accepted|©|copyright|\()\D{0,30}((?:19|20)\d{2})\b", front, re.I)
        theories = sorted({norm_text(next(filter(None, m))) for m in _THEORY.findall(" ".join(papers._text(secs[k]) for k in ("abstract", "introduction", "related_work", "discussion") if k in secs)) if any(m)})
        studies.append(clean({
            "id": f"S{len(studies) + 1}", "file": f.name, "title": r["title"], "year": int(yr[1]) if yr else None, "doi": r["doi"], "checked_by": None,
            "method": [x["design"] for x in r["designs"][:2]], "population": [], "setting": [], "theory": [], "theory_mentions": theories[:6], "data": [], "application": [],
            "sample_size": r["sample_sizes"][0]["n"] if r["sample_sizes"] else None,
            "objectives": papers._hits(secs, ["abstract", "introduction"], _AIM, 4), "findings": [{**h, "direction_draft": _direction(h["text"])} for h in r["results"]],
            "limitations": r["limitations"], "future_work": papers._hits(secs, [k for k in ("discussion", "limitations", "conclusion") if k in secs] or body, _FUTURE, 6),
            "injection_flags": r["injection_flags"]}))
    if not studies:
        raise PhdriError("no_text", "No paper in the folder could be read.", "; ".join(f"{x['file']}: {x['message']}" for x in failures[:5]))
    data = {"question": "", "note": "Draft made by pattern matching. Correct each study against its paper, code the empty fields, add 'about' and 'direction' to findings, then set checked_by to your name.",
            "expected": {}, "search_log": [], "targeted_searches": [], "failures": failures, "studies": studies}
    res = {"studies": len(studies), "failures": failures, "to_code_by_hand": ["population", "setting", "theory", "data", "application", "findings.about", "findings.direction"], "status": "draft_unverified"}
    if out:
        p = check_path(out, must_exist=False)
        if p.exists():
            raise PhdriError("would_overwrite", f"'{p.name}' already exists.", "It may hold your corrections. Choose a new name.")
        return {**res, "file": str(write_atomic(p, json.dumps(data, indent=2, ensure_ascii=False)))}
    return {**res, "evidence": data}


def _load(data) -> dict:
    data = validate(data, "gap-evidence")
    ids = [s["id"] for s in data["studies"]]
    twice = sorted(k for k, n in Counter(ids).items() if n > 1)
    if twice:
        raise PhdriError("invalid_input", f"Study id(s) used twice: {twice}")
    if len(ids) < 2:
        raise PhdriError("too_few_studies", "Comparing studies needs at least two.", "For one paper, use paper analyse.")
    return data


def _cite(s, item=None, why=None) -> dict:
    return {"study": s["id"], "title": s.get("title"), "year": s.get("year"), "doi": s.get("doi"), "page": (item or {}).get("page"), "section": (item or {}).get("section"), "quote": (item or {}).get("text"), "why": why, "checked": bool(s.get("checked_by"))}


def contradictions(data: dict) -> dict:
    """Studies that report different directions for the same relationship, with the ways in which the studies differ."""
    data = _load(data)
    groups, wording = defaultdict(list), {}
    for s in data["studies"]:
        for f in s.get("findings", []):
            if f.get("about") and f.get("direction"):
                k = norm_text(f["about"].replace(">", " to "))
                wording.setdefault(k, f["about"])
                groups[k].append((s, f))
    out = []
    for k, xs in groups.items():
        sides = defaultdict(list)
        for s, f in xs:
            sides[f["direction"]].append((s, f))
        real = [d for d in sides if d != "mixed"]
        if len(real) < 2 or len({s["id"] for s, _ in xs}) < 2:
            continue
        kind = "opposite directions" if {"positive", "negative"} <= set(real) else "effect against no clear effect"
        diffs = []
        for d in DIMENSIONS:
            per = {side: sorted({v for s, _ in sides[side] for v in _vals(s, d)}) for side in real}
            if any(per.values()) and len({tuple(v) for v in per.values()}) > 1:
                diffs.append({"dimension": d, **per})
        ns = {side: [s.get("sample_size") for s, _ in sides[side] if s.get("sample_size")] for side in real}
        if all(ns.values()) and max(max(v) for v in ns.values()) >= 3 * min(max(v) for v in ns.values()):
            diffs.append({"dimension": "sample size", **ns})
        out.append({"about": wording[k], "kind": kind, "sides": {side: [_cite(s, f, f"reports {side}") for s, f in ys] for side, ys in sides.items()}, "differences_to_examine": diffs,
                    "caution": "A result that is not significant is not evidence of no effect. Compare the estimates and intervals first." if "none" in real else None})
    hints = []
    items = [(s, f, f.get("direction_draft"), {w for w in norm_text(f["text"]).split() if len(w) > 3 and w not in _STOP and not w.isdigit()}) for s in data["studies"] for f in s.get("findings", []) if not f.get("about")]
    for i, (s, f, a, wa) in enumerate(items):
        for t, g, b, wb in items[i + 1:]:
            if s["id"] != t["id"] and a and b and a != b and "mixed" not in (a, b) and len(wa & wb) >= 3:
                hints.append({"studies": [s["id"], t["id"]], "shared_words": sorted(wa & wb)[:8], "texts": [_cite(s, f, a), _cite(t, g, b)]})
    return clean({"contradictions": sorted(out, key=lambda c: c["kind"] != "opposite directions"), "relationships_compared": len(groups), "to_check": hints[:20],
                  "note": "'to_check' lists sentences that share words and seem to differ in direction. They were not coded, so they count as nothing until a reader codes 'about' and 'direction'."})


def _coverage(data, today) -> dict:
    log = [x for x in data.get("search_log", []) if x.get("query") and x.get("date")]
    dbs, dates = sorted({x["database"] for x in log}), sorted(x["date"] for x in log)
    years = sorted(s["year"] for s in data["studies"] if s.get("year"))
    limits = []
    if not log:
        limits.append("No search with its string and date is recorded, so nothing can be said about papers outside this set.")
    elif len(dbs) == 1:
        limits.append(f"Only {dbs[0]} was searched.")
    if len(data["studies"]) < 10:
        limits.append(f"Only {len(data['studies'])} studies are coded.")
    unread = [s["id"] for s in data["studies"] if not s.get("checked_by")]
    if unread:
        limits.append(f"{len(unread)} of {len(data['studies'])} records were not checked against the paper by a named reader.")
    old = None
    if dates:
        try:
            old = (dt.date.fromisoformat(today) - dt.date.fromisoformat(dates[-1])).days
        except ValueError as exc:
            raise PhdriError("invalid_input", "Search dates must be written YYYY-MM-DD.") from exc
        if old > 365:
            limits.append(f"The last search is {old} days old.")
    undated = [s["id"] for s in data["studies"] if not s.get("year")]
    if undated:
        limits.append(f"No publication year for {', '.join(undated[:10])}.")
    if data.get("failures"):
        limits.append(f"{len(data['failures'])} file(s) could not be read and are not in the comparison.")
    return {"databases": dbs, "searches": len(log), "last_search": dates[-1] if dates else None, "days_since_search": old, "studies": len(data["studies"]), "checked": len(data["studies"]) - len(unread), "years": [years[0], years[-1]] if years else None, "limits": limits}


def _grade(gap, cov, targeted) -> dict:
    """Points for the record behind a gap, then ceilings that no number of points can lift."""
    said = [e for e in gap["supporting"] if e["quote"] and (e["page"] is not None or e["section"])]
    papers_ = {e["study"] for e in said}
    checked = {e["study"] for e in gap["supporting"] if e["checked"]}
    filled = [e for e in gap["contradicting"]]
    found = [r for t in targeted for r in t["relevant"]]
    parts = {"papers_that_say_so_with_location": len(papers_), "read_by_a_person": len(checked), "databases_searched": len(cov["databases"]), "targeted_searches": len(targeted), "studies_against": len(filled) + len(found)}
    aimed = {t["database"] for t in targeted}
    points = [{"for": "papers that state the need, with a page or section", "points": min(3, len(papers_)), "max": 3}, {"for": "databases in the search log", "points": min(2, len(cov["databases"])), "max": 2},
              {"for": "databases in which a search aimed at this gap", "points": min(2, len(aimed)), "max": 2}]
    score = sum(x["points"] for x in points)
    level, caps = (3 if score >= 6 else 2 if score >= 4 else 1), []

    def cap(n, why):
        nonlocal level
        if level > n:
            level = n
        caps.append(why)

    if not cov["databases"] and not targeted:
        cap(0, "No search is recorded.")
    if not targeted:
        cap(1 if gap["basis"] == "absence" else 2, "No search aimed at this gap is recorded.")
    if gap["basis"] == "absence" and not papers_:
        cap(2, "It rests on papers not being found, and no paper says it is needed.")
    behind = len({e["study"] for e in gap["supporting"]})
    if behind and len(checked) < behind / 2:
        cap(1, "Fewer than half of the supporting records were checked by a reader.")
    elif not behind and cov["checked"] < cov["studies"] / 2:
        cap(1, "Fewer than half of the coded studies were checked by a reader.")
    if cov["days_since_search"] and cov["days_since_search"] > 365:
        cap(2, "The search is more than a year old.")
    if found:
        cap(0, "A search aimed at this gap found work that already addresses it: " + "; ".join(found[:3]))
    elif len(filled) >= 3:
        cap(0, f"{len(filled)} studies in this set already address it.")
    elif filled:
        cap(1, f"{len(filled)} study(ies) in this set already address part of it.")
    more = []
    if found or len(filled) >= 3:
        more.append("Nothing in the record can raise this. Read the work that already addresses it, and restate or drop the gap.")
    else:
        if len(aimed) < 2:
            more.append(f"Run the suggested search in {'two databases' if not aimed else 'a second database'}, and record what it finds. It may also lower the grade.")
        if behind and len(checked) < behind / 2 or not behind and cov["checked"] < cov["studies"] / 2:
            more.append("Check the records against their papers and enter the reader's name.")
        if len(cov["databases"]) < 2:
            more.append("Search at least two databases for the topic, and record string and date.")
        if cov["days_since_search"] and cov["days_since_search"] > 365:
            more.append("Repeat the search.")
        if len(papers_) < 3:
            more.append(f"Look for papers that state this need themselves; {len(papers_)} do so with a page or section.")
        if filled:
            more.append("Read the studies listed against it, and limit the gap to what they leave open.")
    return {"level": GRADES[level], "score": score, "out_of": 7, "points": points, "level_from_points": ("weak", "moderate", "strong")[(score >= 4) + (score >= 6)], "parts": parts, "held_back_by": caps, "to_strengthen": more}


def _ask(kind, label, data):
    """A search that could show the gap to be filled. For work that leans on one thing, look for the work that does not."""
    but = label.startswith("reliance on ")
    label = label.removeprefix("reliance on ")
    topic = data.get("question") or "[your topic terms]"
    return f"({topic.rstrip('?')}) {'NOT' if but else 'AND'} (\"{label}\")"


def analyse(data: dict, today: str | None = None, dominant: float = .7) -> dict:
    """Propose gaps of seven kinds and grade the evidence for each."""
    data = _load(data)
    for t in data.get("targeted_searches", []):  # "geographic" until version 3.1.1
        t["gap"] = re.sub(r"^geographic:", "setting:", t["gap"])
    today = today or dt.date.today().isoformat()
    studies, cov, gaps = data["studies"], _coverage(data, today), []

    def add(kind, key, statement, basis, support, against, needed, questions):
        years = sorted(e["year"] for e in support + against if e["year"])
        gaps.append({"id": f"{kind}:{norm_text(key).replace(' ', '-')}", "kind": kind, "statement": statement, "basis": basis, "supporting": support, "contradicting": against,
                     "publication_years": [years[0], years[-1]] if years else None, "research_needed": needed, "unresolved_questions": questions, "check_with": _ask(kind, key, data)})

    # 1. Weaknesses that papers report about themselves
    for name, (kind, rx, needed) in _WEAK.items():
        hits = [(s, i) for s in studies for i in [*s.get("limitations", []), *s.get("future_work", [])] if re.search(rx, i["text"], re.I)]
        first = {}
        for s, i in hits:
            first.setdefault(s["id"], (s, i))
        if len(first) >= 2:
            add(kind, name, f"{len(first)} of {len(studies)} studies report a limit that concerns {name}. Work with {needed} may be missing.", "reported",
                [_cite(s, i, "reports this limit or asks for this work") for s, i in first.values()], [], f"A study with {needed}.",
                ["Has a later study already done this?", "Would removing this limit change the answer, or only its precision?"])
    # 2. Values that matter but are absent or rare, and one value that dominates
    for d, kind in DIMENSIONS.items():
        coded = [s for s in studies if _vals(s, d)]
        count = Counter(norm_text(v) for s in coded for v in set(_vals(s, d)))
        for want in data.get("expected", {}).get(d, []):
            have = [s for s in studies if norm_text(want) in map(norm_text, _vals(s, d))]
            if len(have) <= 1 and coded:
                calls = [(s, i) for s in studies for i in [*s.get("limitations", []), *s.get("future_work", [])] if norm_text(want) in norm_text(i["text"])]
                add(kind, want, f"Of {len(coded)} studies coded for {d}, {len(have) or 'none'} cover{'s' if len(have) == 1 else ''} '{want}'.", "absence",
                    [_cite(s, i, "names this as missing or needed") for s, i in calls], [_cite(s, None, f"already covers '{want}'") for s in have],
                    f"First a search for '{want}' itself. If it finds nothing, a study that includes it.",
                    [f"Is '{want}' absent, or described with another word?", "Is there a good reason why nobody studied it, such as it being unimportant or not feasible?"])
        if len(coded) >= 5 and count:
            top, n = count.most_common(1)[0]
            if n / len(coded) >= dominant and len(count) >= 1:
                rest = [s for s in coded if top not in map(norm_text, _vals(s, d))]
                add(kind, f"reliance on {top}", f"{n} of {len(coded)} coded studies share one {d}: {top}. The evidence may depend on it.", "pattern",
                    [_cite(s, None, f"{d}: {top}") for s in coded if s not in rest], [_cite(s, None, f"uses another {d}: {', '.join(_vals(s, d))}") for s in rest],
                    f"A comparison across more than one {d}.", [f"Do the studies with another {d} reach the same answer?"])
    # 3. Disagreement
    con = contradictions(data)
    for c in con["contradictions"]:
        both = [e for side, xs in c["sides"].items() for e in xs]
        dif = ", ".join(x["dimension"] for x in c["differences_to_examine"]) or "nothing that was coded"
        add("contradiction", c["about"], f"Studies disagree on '{c['about']}': " + ", ".join(f"{len(v)} {k}" for k, v in c["sides"].items()) + f". The two sides differ in {dif}.", "disagreement", both, [],
            "A study or pooled analysis that varies what the two sides differ in.", ["Do the studies measure the same thing?", "Do the intervals overlap, so that there is no real disagreement?"])
    for g in gaps:
        g["confidence"] = _grade(g, cov, [t for t in data.get("targeted_searches", []) if t["gap"] == g["id"]])
    known = {g["id"] for g in gaps}
    stray = sorted({t["gap"] for t in data.get("targeted_searches", [])} - known)
    gaps.sort(key=lambda g: (-GRADES.index(g["confidence"]["level"]), -len(g["supporting"]), g["id"]))
    return clean({"question": data.get("question"), "as_of": today, "gaps": gaps, "by_kind": dict(Counter(g["kind"] for g in gaps)), "coverage": cov,
                  "uncoded": {d: [s["id"] for s in studies if not _vals(s, d)] for d in DIMENSIONS if any(not _vals(s, d) for s in studies)}, "unknown_targets": stray, "to_check": con["to_check"],
                  "note": "Not finding papers does not prove that a gap exists. Confidence describes the record behind a gap, not its importance, and never means that a study would be new. The researcher decides."})


def compare(old: dict, new: dict) -> dict:
    """What changed between two saved results of gap analyse."""
    for x in (old, new):
        if not isinstance(x, dict) or not isinstance(x.get("gaps"), list) or not all(isinstance(g, dict) and "id" in g and "level" in g.get("confidence", {}) for g in x["gaps"]):
            raise PhdriError("invalid_input", "Give two saved outputs of gap analyse, the older one first.")
    a, b = ({g["id"]: g for g in x["gaps"]} for x in (old, new))
    rows = [{"id": k, "statement": b[k]["statement"], "before": a[k]["confidence"]["level"], "now": b[k]["confidence"]["level"], "score_before": a[k]["confidence"].get("score"), "score_now": b[k]["confidence"].get("score"),
             "held_back_by": b[k]["confidence"].get("held_back_by", [])} for k in b if k in a]
    rank = lambda r: GRADES.index(r["now"]) - GRADES.index(r["before"])
    return {"from": old.get("as_of"), "to": new.get("as_of"), "raised": [r for r in rows if rank(r) > 0], "lowered": [r for r in rows if rank(r) < 0], "same": [r["id"] for r in rows if not rank(r)],
            "new": [k for k in b if k not in a], "gone": [k for k in a if k not in b], "note": "A lowered grade is a useful result: it may have saved a project that was already done."}


def verify(data: dict, folder) -> dict:
    """Check that every quoted passage really is on the page given, in the paper itself."""
    from .documents import load

    data, base = _load(data), check_path(folder)
    rows, docs = [], {}
    flat = lambda t: re.sub(r"\W+", "", (t or "").casefold())
    for s in data["studies"]:
        items = [(k, i) for k in ("objectives", "findings", "limitations", "future_work") for i in s.get(k, [])]
        name = s.get("file")
        if not name or Path(name).name != name or not (base / name).is_file():
            rows += [{"study": s["id"], "field": k, "page": i.get("page"), "status": "file_not_available", "quote": i["text"][:120]} for k, i in items]
            continue
        doc = docs.setdefault(name, load(base / name))
        pages = {str(p["page"]): flat(p["text"]) for p in doc["pages"]}
        whole = "".join(pages.values())
        for k, i in items:
            q = flat(i["text"])
            where = [n for n, t in pages.items() if q and q in t]
            st = "confirmed" if str(i.get("page")) in where or (where and list(pages) == ["None"]) else "wrong_page" if where else "spans_pages" if q and q in whole else "not_found"
            rows.append({"study": s["id"], "field": k, "page": i.get("page"), "status": st, **({"found_on": where} if st == "wrong_page" else {}), "quote": i["text"][:120]})
    n = Counter(r["status"] for r in rows)
    return {"passages": len(rows), "counts": dict(n), "problems": [r for r in rows if r["status"] in ("not_found", "wrong_page")], "unchecked": n["file_not_available"], "passed": not (n["not_found"] or n["wrong_page"] or n["file_not_available"]),
            "note": "This confirms the words and the page. Whether the passage means what the coding says needs a reader."}


def report(result: dict, out) -> dict:
    """Write the gap report. Every gap shows its papers, pages, search coverage and what would change its grade."""
    if not isinstance(result, dict) or "gaps" not in result or "coverage" not in result:
        raise PhdriError("invalid_input", "Give the saved output of gap analyse.")
    dst = check_path(out, must_exist=False)
    if dst.suffix.lower() != ".md":
        raise PhdriError("bad_format", "The gap report is written as .md.")
    if dst.exists():
        raise PhdriError("would_overwrite", f"'{dst.name}' already exists.", "Choose a new file name.")
    c = result["coverage"]
    esc = lambda t: re.sub(r"\s+", " ", str(t)).replace("|", "\\|").replace("<", "&lt;")

    def line(e):
        ref = f"{e['study']}" + (f", {esc(e['title'])}" if e.get("title") else "") + f" ({e['year'] or 'year not recorded'})" + (f", p. {e['page']}" if e.get("page") is not None else f", section {esc(e['section'])}" if e.get("section") else ", no page")
        return f"- {ref}: {e['why']}" + (f". \"{esc(e['quote'])}\"" if e.get("quote") else "") + ("" if e["checked"] else " [not checked by a reader]")

    L = ["# Research gap report", "", f"Question: {esc(result.get('question') or 'not recorded')}", "", f"Prepared {result['as_of']} from {c['studies']} coded studies.", "", "## What was searched", "",
         f"Databases: {', '.join(c['databases']) or 'none recorded'}. Last search: {c['last_search'] or 'not recorded'}. Publication years: {'-'.join(map(str, c['years'])) if c['years'] else 'not recorded'}.", ""]
    L += [f"- {x}" for x in c["limits"]] + ["", "Not finding papers does not prove that a gap exists.", "", "## Summary", "", "| Gap | Kind | Evidence | For | Against |", "|---|---|---|---|---|"]
    L += [f"| {esc(g['statement'])} | {g['kind']} | {g['confidence']['level']} | {len(g['supporting'])} | {len(g['contradicting'])} |" for g in result["gaps"]] + [""]
    for n, g in enumerate(result["gaps"], 1):
        L += [f"## {n}. {esc(g['statement'])}", "", f"Reference: `{g['id']}`. Kind: {g['kind']}. Evidence: **{g['confidence']['level']}**.", "", "Supporting:", "", *([line(e) for e in g["supporting"]] or ["- No paper says this. It rests on nothing being found."]), ""]
        if g["contradicting"]:
            L += ["Against:", "", *[line(e) for e in g["contradicting"]], ""]
        if g["confidence"].get("points"):
            L += [f"Score: {g['confidence']['score']} of {g['confidence']['out_of']}. " + "; ".join(f"{x['for']}: {x['points']} of {x['max']}" for x in g["confidence"]["points"]) + ".", ""]
        L += ["What holds the grade back:", "", *([f"- {x}" for x in g["confidence"]["held_back_by"]] or ["- Nothing in the rules. Judgement is still needed."]), "", *(["What would make the record stronger:", "", *[f"- {x}" for x in g["confidence"]["to_strengthen"]], ""] if g["confidence"].get("to_strengthen") else []), "Open questions:", "", *[f"- {x}" for x in g["unresolved_questions"]], "",
              f"Research needed: {g['research_needed']}", "", f"Search to run next: `{esc(g['check_with'])}`", ""]
    L += ["## How the grades work", "", "`unsupported`, `weak`, `moderate` and `strong` describe the record behind a gap: papers that state it with a page, databases searched, searches aimed at it, and whether a person checked the records. They do not describe importance or novelty.", ""]
    write_atomic(dst, "\n".join(L))
    return {"file": str(dst), "gaps": len(result["gaps"]), "strong": sum(g["confidence"]["level"] == "strong" for g in result["gaps"])}




def save(obj, out) -> str:
    return str(write_atomic(out, json.dumps({**clean(obj), "saved_at": now()}, indent=2, ensure_ascii=False)))
