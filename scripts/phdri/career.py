"""Academic record, CV, and checks that nothing in an application goes beyond the record."""
from __future__ import annotations

import datetime as dt
import re

from .common import PhdriError, clean, norm_text, similarity, validate
from .sources import problem, today as _today
from .writer import blank, write

LISTS = ("education", "positions", "funding", "awards", "teaching", "supervision", "talks", "service", "outputs", "skills")
HEAD = {"education": "Education", "positions": "Positions", "funding": "Funding", "awards": "Awards", "teaching": "Teaching", "supervision": "Supervision", "talks": "Talks", "service": "Service to the community", "outputs": "Other outputs", "skills": "Skills", "publications": "Publications", "breaks": "Career breaks"}
ORDER = {"faculty": ["positions", "education", "publications", "funding", "teaching", "supervision", "awards", "talks", "service", "outputs", "skills"],
         "postdoc": ["education", "positions", "publications", "outputs", "funding", "awards", "talks", "teaching", "supervision", "skills", "service"],
         "fellowship": ["education", "positions", "funding", "awards", "publications", "outputs", "talks", "supervision", "teaching", "service", "skills"],
         "teaching": ["positions", "education", "teaching", "supervision", "service", "publications", "awards", "talks", "funding", "outputs", "skills"],
         "industry": ["positions", "skills", "outputs", "education", "awards", "publications", "talks", "teaching", "supervision", "funding", "service"]}


def _iv(e):
    f = lambda s, end: None if not s else dt.date.max if s == "present" else dt.date(int(s[:4]), int(s[5:7] or (12 if end else 1)), int(s[8:10] or 28 if end else s[8:10] or 1))
    return f(e.get("start"), False), f(e.get("end"), True)


def check(rec: dict, online=False, today=None) -> dict:
    """What has no evidence, does not fit together, or needs another look."""
    validate(rec, "career")
    from .rdm import valid_orcid

    now, out = _today(today), []
    add = lambda level, where, what: out.append({"level": level, "where": where, "problem": what})
    me = rec["person"]
    if me.get("orcid") and not valid_orcid(me["orcid"]):
        add("error", "person", "The ORCID fails its check digit.")
    names = {norm_text(me["family"]), *map(norm_text, me.get("former_names") or [])}
    for k in LISTS:
        for e in rec.get(k) or []:
            w = f"{k}: {e['title']}"
            try:
                a, b = _iv(e)
                if e.get("date"):
                    a = a or _iv({"start": e["date"]})[0]
            except ValueError:
                add("error", w, "A date does not exist.")
                continue
            if a and b and b < a:
                add("error", w, "It ends before it starts.")
            if a and a > now:
                add("warning", w, "It starts in the future. Write 'from' and the date.")
            if k in ("education", "positions", "funding", "awards") and not e.get("evidence"):
                add("gap", w, "No evidence is recorded: certificate, contract, award letter or public page.")
            if k == "education" and not e.get("end") and not e.get("date"):
                add("gap", w, "No end date. If the degree is not finished, say 'expected' or 'in progress'.")
            if k == "education" and b and b != dt.date.max and b > now and not re.search(r"expected|progress|candidate|submitted", f"{e.get('status') or ''} {e.get('detail') or ''}", re.I):
                add("error", w, "The degree ends in the future, and it is not marked as expected.")
            if k == "funding" and not e.get("role"):
                add("gap", w, "Your role is missing: lead applicant, co-applicant, team member.")
            if k == "funding" and re.search(r"submitted|review|pending|reject|declin", e.get("status") or "", re.I):
                add("note", w, f"Status '{e['status']}': it is listed apart from funding that was received.")
    P = rec.get("publications") or []
    for i, p in enumerate(P):
        w = f"publication: {p['title']}"
        if p.get("authors") and not names & {norm_text(a["family"]) for a in p["authors"]}:
            add("error", w, "Your name is not among the authors. Add a former name if you published under it.")
        if not p.get("authors"):
            add("gap", w, "The authors are missing. Give all, in the order of the publication.")
        if p["status"] == "published":
            if not p.get("doi") and not p.get("url"):
                add("gap", w, "Published, but there is no DOI or link.")
            if not p.get("year"):
                add("gap", w, "The year is missing.")
            elif p["year"] > now.year:
                add("error", w, "The year lies in the future.")
        elif p["status"] == "accepted" and not p.get("evidence"):
            add("gap", w, "Accepted, but the acceptance letter is not recorded.")
        elif p["status"] in ("under review", "in preparation") and p.get("doi"):
            add("warning", w, "It has a DOI. Is it a preprint, or already published?")
        for q in P[:i]:
            if similarity(p["title"], q["title"]) > .93:
                add("warning", w, "It is listed twice, perhaps as preprint and article. Show it once, or link the versions.")
    if online:
        from .citations import verify_doi

        for p in P:
            if p.get("doi"):
                v = verify_doi(p["doi"], p["title"], p.get("year"), (p.get("authors") or [None])[0])
                if v["status"] != "verified":
                    add("error" if v["status"] in ("mismatch", "not_found", "retracted") else "note", f"publication: {p['title']}", f"DOI {v['status']}: {v['reason']}")
    ivs = sorted((iv for k in ("education", "positions", "breaks") for e in rec.get(k) or [] if all(iv := _iv(e))), key=lambda x: x[0]) if not any("does not exist" in x["problem"] for x in out) else []
    end, gaps = None, []
    for a, b in ivs:
        if end and (a - end).days > 183:
            gaps.append({"from": str(end), "to": str(a)})
        end = max(end or b, b)
    for r in rec.get("referees") or []:
        if not r.get("agreed_on"):
            add("warning", f"referee: {r['name']}", "No agreement is recorded. Ask before you name them.")
    count = {s: sum(p["status"] == s for p in P) for s in ("published", "accepted", "preprint", "under review", "in preparation")}
    return clean({"problems": sorted(out, key=lambda x: ("error", "warning", "gap", "note").index(x["level"])), "ready": not any(x["level"] == "error" for x in out), "publications": count, "times_without_entry": gaps, "doi_checked_online": online,
                  "note": "This compares the record with itself" + (" and with the DOI registries" if online else "; DOIs were not looked up") + ". It cannot confirm a degree or a post. You do not have to explain a gap; decide what you want to say."})


def _line(e):
    when = e.get("date") or " to ".join(x for x in (e.get("start"), e.get("end")) if x)
    return f"- **{e['title']}**" + (f", {e['place']}" if e.get("place") else "") + (f" ({when})" if when else f" ({blank('date')})") + "".join(f". {x}" for x in (e.get("role"), e.get("amount"), e.get("status"), e.get("detail")) if x)


def _pub(p, me, style):
    from .citations import FIELDS, format_reference

    r = {k: v for k, v in p.items() if k in FIELDS and k != "id"} | {"type": p.get("type") or "article"}
    t = format_reference(r, style)["text"]
    t = re.sub(re.escape(me["family"]), f"**{me['family']}**", t, count=1)
    return t + (f" Contribution: {p['contribution']}" if p.get("contribution") else "")


def cv(rec: dict, out, kind="postdoc", style="apa", narrative=False) -> dict:
    """A CV from the record. What was not received, not finished or not accepted stands under its own heading."""
    if kind not in ORDER:
        raise PhdriError("invalid_input", f"Unknown kind '{kind}'.", "Use: " + ", ".join(ORDER))
    r = check(rec)
    bad = [x for x in r["problems"] if x["level"] == "error"]
    if bad:
        raise PhdriError("record_has_errors", f"{len(bad)} errors have to be corrected first: {bad[0]['where']}: {bad[0]['problem']}", "Run: career check")
    me = rec["person"]
    L = [f"# {' '.join(filter(None, [me.get('given'), me['family']]))}", "", *([me["position"], ""] if me.get("position") else []), " | ".join(filter(None, [me.get("email"), f"ORCID {me['orcid']}" if me.get("orcid") else None, *(me.get("links") or [])])) or blank("contact"), ""]
    if me.get("summary"):
        L += [me["summary"], ""]
    if narrative:
        for q, ks in (("How have you contributed to new ideas, tools, methods or knowledge?", ("publications", "outputs")), ("How have you contributed to the development of others?", ("teaching", "supervision")), ("How have you contributed to the wider research community?", ("service", "talks")), ("How have you contributed to society?", ("outputs", "awards"))):
            facts = [e["title"] for k in ks for e in rec.get(k) or [] if k != "publications" or e["status"] == "published"][:6]
            L += [f"## {q}", "", blank("your answer in 150 to 250 words, about two or three of the entries below"), "", *([f"- {f}" for f in facts] or [blank("no entry in the record yet")]), ""]
    for k in ORDER[kind]:
        if k == "publications":
            P = rec.get("publications") or []
            for s, h in (("published", "Publications"), ("accepted", "Accepted, not yet published"), ("preprint", "Preprints, not peer reviewed"), ("under review", "Submitted, under review"), ("in preparation", "In preparation")):
                ps = sorted((p for p in P if p["status"] == s), key=lambda p: -(p.get("year") or 9999))
                if ps and not (s == "in preparation" and kind in ("faculty", "fellowship")):
                    L += [f"## {h}", "", *[f"{i}. {_pub(p, me, style)}" for i, p in enumerate(ps, 1)], ""]
            continue
        E = sorted(rec.get(k) or [], key=lambda e: "9999" if e.get("end") == "present" else e.get("end") or e.get("date") or e.get("start") or "", reverse=True)
        wait = [e for e in E if k == "funding" and re.search(r"submitted|review|pending|reject|declin", e.get("status") or "", re.I)]
        have = [e for e in E if e not in wait]
        if have:
            L += [f"## {HEAD[k]}", "", *map(_line, have), ""]
        if wait:
            L += ["## Applications not funded or not decided", "", *map(_line, wait), ""]
    if rec.get("breaks"):
        L += ["## Career breaks", "", *map(_line, rec["breaks"]), ""]
    if rec.get("languages"):
        L += ["## Languages", "", ", ".join(rec["languages"]), ""]
    ref = [x for x in rec.get("referees") or [] if x.get("agreed_on")]
    if ref:
        L += ["## Referees", "", *[f"- {x['name']}" + (f", {x['contact']}" if x.get("contact") else "") for x in ref], ""]
    return {**write(L, out), "kind": kind, "left_out": [f"in preparation: {p['title']}" for p in rec.get("publications") or [] if p["status"] == "in preparation" and kind in ("faculty", "fellowship")] + [f"referee without agreement: {x['name']}" for x in rec.get("referees") or [] if not x.get("agreed_on")],
            "still_open": [x for x in r["problems"] if x["level"] in ("warning", "gap")], "note": "Only entries of the record were used. Adapt length and order to the rules of the call. Check photo, birth date and family status: many countries advise against them."}


_NUM = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())} | {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety hundred".split(), 2)}
_NUM |= {f"{t}-{u}": _NUM[t] + _NUM[u] for t in "twenty thirty forty fifty sixty seventy eighty ninety".split() for u in "one two three four five six seven eight nine".split()}
_COUNT = re.compile(r"\b(\d{1,4}|" + "|".join(sorted(_NUM, key=len, reverse=True)) + r")\s+((?:[\w-]+\s+){0,3}?)(publications?|papers?|articles?|courses?|modules?|students?|theses|grants?|awards?|prizes?|talks?|datasets?|patents?)\b", re.I)
_KEYS = {"publication": "publications", "paper": "publications", "article": "publications", "course": "teaching", "module": "teaching", "student": "supervision", "thes": "supervision", "grant": "funding", "award": "awards", "prize": "awards", "talk": "talks", "dataset": "outputs", "patent": "outputs"}
_STRONG = re.compile(r"\b(world[- ]class|world[- ]leading|internationally (?:renowned|recogni[sz]ed)|leading (?:expert|researcher|authority)|pioneer(?:ed|ing)?|first ever|unique(?:ly)?|unparalleled|ground-?breaking|outstanding|extensive experience|highly cited|renowned|expert in)\b", re.I)
_DEGREE = re.compile(r"\b(Ph\.?\s?D\.?|doctorate|doctoral degree|D\.?Phil\.?|M\.?Sc\.?|M\.?A\.|MBA|M\.?Tech\.?|B\.?Sc\.?|B\.?Tech\.?|habilitation)(?!\w)", re.I)


def support(text: str, rec: dict) -> dict:
    """Compare a letter or statement with the record: counts, degrees, prizes, strong words. Unsupported sentences are listed, not corrected."""
    validate(rec, "career")
    if len(text.split()) < 20:
        raise PhdriError("invalid_input", f"The text has {len(text.split())} words. At least 20 words are needed.", "Give the whole letter or statement as a file, not a single sentence. For one sentence, compare it with the record by eye.")
    rows = []
    add = lambda s, kind, why: rows.append({"sentence": s.strip()[:300], "kind": kind, "why": why})
    P = rec.get("publications") or []
    edu = norm_text(" ".join(f"{e['title']} {e.get('status') or ''} {e.get('detail') or ''}" for e in rec.get("education") or []))
    done = norm_text(" ".join(e["title"] for e in rec.get("education") or [] if (e.get("end") or e.get("date") or "9999") != "present" and (e.get("end") or e.get("date") or "9999") <= str(dt.date.today()) and not re.search(r"expected|progress|candidate", f"{e.get('status') or ''} {e.get('detail') or ''}", re.I)))
    deg = lambda t: norm_text(re.sub(r"[.\s]", "", t)).replace("doctorate", "phd").replace("doctoraldegree", "phd").replace("dphil", "phd")
    flat = lambda t: re.sub(r"\s", "", t).replace("doctorofphilosophy", "phd").replace("doctorate", "phd").replace("masterofscience", "msc").replace("bachelorofscience", "bsc")
    for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", re.sub(r"\s+", " ", text)):
        for m in _COUNT.finditer(s):
            n = int(m[1]) if m[1].isdigit() else _NUM[m[1].lower()]
            if n > 1900 or re.search(r"\b(?:this|these|other|by|of the)\s*$", s[:m.start()], re.I):
                continue
            k = next(v for a, v in _KEYS.items() if m[3].lower().startswith(a))
            have = sum(p["status"] in ("published", "accepted") for p in P) if k == "publications" else len(rec.get(k) or [])
            if n > have:
                add(s, "count", f"The text says {n} {m[3]}, and the record holds {have}" + (" published or accepted" if k == "publications" else "") + ".")
        for m in _DEGREE.finditer(s):
            d = deg(m[1])
            if d not in flat(edu):
                add(s, "degree", f"'{m[1]}' is not in the record.") if re.search(r"\b(?:my|I (?:hold|have|earned|received|completed|obtained))\b", s) else None
            elif d not in flat(done) and re.search(r"\b(?:hold|have a|earned|received|completed|obtained)\b", s, re.I):
                add(s, "degree", f"'{m[1]}' is in the record, and it is not finished.")
        for m in _STRONG.finditer(s):
            add(s, "strong words", f"'{m[0]}' is a judgement. Replace it with a fact from the record.")
        for m in re.finditer(r"\b(?:awarded|won|received)\s+(?:the|a|an)\s+((?:[A-Z][\w'’-]+\s*){2,7})", s):
            if not any(similarity(m[1], e["title"]) > .6 or norm_text(m[1]) in norm_text(e["title"]) or norm_text(e["title"]) in norm_text(m[1]) for k in ("awards", "funding", "education") for e in rec.get(k) or []):
                add(s, "award", f"'{m[1].strip()}' is not in the record.")
    from .integrity import injection_flags

    return clean({"sentences_to_check": rows, "supported_by_the_record": not rows, "suspicious_text": injection_flags(text), "note": "Only counts, degrees, named awards and strong words are compared. Everything else needs your own reading. No finding does not mean that every sentence is true."})


def match(rec: dict, job: dict, today=None) -> dict:
    """Criteria of a post beside entries of the record. The person names the entries that show each criterion."""
    validate(rec, "career")
    now = _today(today)
    have = {e["id"]: (k, e) for k in (*LISTS, "publications") for e in rec.get(k) or [] if e.get("id")}
    crit = job.get("criteria")
    if not job.get("title") or not isinstance(crit, list) or not crit or any(not isinstance(c, dict) or not c.get("text") for c in crit):
        raise PhdriError("invalid_input", 'Give {"title", "source", "checked_on", "deadline", "criteria": [{"text", "essential": true, "shown_by": ["id"]}]}.')
    rows = []
    for c in crit:
        ids = c.get("shown_by") or []
        lost = [i for i in ids if i not in have]
        rows.append({"criterion": c["text"], "essential": bool(c.get("essential")), "shown_by": [have[i][1]["title"] for i in ids if i in have], "unknown_ids": lost, "state": "evidence named" if any(i in have for i in ids) else "no evidence named"})
    from .sources import day

    due = day(job.get("deadline"), "deadline")
    miss = [r["criterion"] for r in rows if r["essential"] and r["state"] != "evidence named"]
    return clean({"post": job["title"], "deadline": due and str(due), "days_left": (due - now).days if due else None, "record_problem": problem(job, now, 14), "criteria": rows, "essential_without_evidence": miss,
                  "note": "This does not predict success. Not meeting every point is no reason not to apply, unless the call calls it a condition. Ask the contact named in the call when unsure."})


def interview(rec: dict, out, kind="postdoc", job=None) -> dict:
    """Preparation sheet: questions, the entries that can answer them, and gaps for the person's own words."""
    validate(rec, "career")
    pub = next((p["title"] for p in sorted((p for p in rec.get("publications") or [] if p["status"] == "published"), key=lambda p: -(p.get("year") or 0))), None)
    T = lambda k: [e["title"] for e in rec.get(k) or []][:3]
    Q = [("Tell us about your research in two minutes.", T("positions") or T("education")), (f"What did you do yourself in '{pub}'?" if pub else "What is your own part in your main work?", [pub] if pub else []), ("What went wrong in a project, and what did you change?", []), ("What would you do in the first year here?", []), ("Which person or facility here do you need, and why?", []), ("Where will you be in five years?", [])]
    Q += {"faculty": [("Which course could you teach next term, and how would you know that students learn?", T("teaching")), ("Which funder will you approach first?", T("funding")), ("How do you lead and support students?", T("supervision"))], "fellowship": [("Why this problem, why now, why you?", T("outputs")), ("What is the largest risk and the other plan?", []), ("How does this make you independent of your supervisor?", T("funding"))],
          "teaching": [("Describe a class that did not work.", T("teaching")), ("How do you include students with different needs?", [])], "industry": [("Which result was used by others?", T("outputs")), ("How do you decide when a result is good enough?", [])]}.get(kind, [("Which method could you teach the group?", T("skills")), ("What do you want to learn here?", [])])
    for c in (job or {}).get("criteria") or []:
        Q.append((f"Show us that you meet: {c['text']}", c.get("shown_by") or []))
    L = [f"# Interview preparation ({kind})", "", "The questions are general practice questions. They are not taken from this employer.", ""]
    for q, f in Q:
        L += [f"## {q}", "", *([f"Entries to use: {'; '.join(f)}", ""] if f else []), blank("your answer: situation, what you did, result, what you learned"), ""]
    L += ["## Your questions to them", "", blank("three questions about the group, support and conditions"), ""]
    return {**write(L, out), "questions": len(Q), "note": "Practise aloud with a person. Answers have to stay within the record."}


def start(person: dict, out, refs=None, project=None) -> dict:
    """A first record from reference files and the project memory. What the files do not show is left for the person to decide."""
    import json

    from .citations import load_references, normalise_doi
    from .common import check_path, write_atomic

    p = check_path(out, must_exist=False)
    if p.exists():
        raise PhdriError("file_exists", f"'{p.name}' exists.", "Choose a new name. An existing record is never overwritten.")
    rec, ask = {"person": person, "publications": []}, []
    types = {"article", "book", "chapter", "conference", "thesis", "webpage"}
    me = norm_text(person.get("family", ""))
    for f in refs or []:
        for r in load_references(f):
            au = [{k: a[k] for k in ("family", "given") if a.get(k)} for a in r.get("authors") or [] if a.get("family")]
            if me not in [norm_text(a["family"]) for a in au]:
                ask.append(f"'{r.get('title')}' does not name {person.get('family')} as author. It was left out.")
                continue
            if not normalise_doi(r.get("doi")):
                ask.append(f"'{r.get('title')}' has no DOI. Add it by hand with its true status.")
                continue
            if any(similarity(r["title"], x["title"]) > .95 for x in rec["publications"]):
                continue
            rec["publications"].append({"id": f"P{len(rec['publications']) + 1}", "title": r["title"], "status": "published", "authors": au, "year": r.get("year"), "doi": normalise_doi(r["doi"]), **({"type": r["type"]} if r.get("type") in types else {}),
                                        **{k: str(r[k]) for k in ("container", "volume", "issue", "pages", "publisher") if r.get(k)}})
    if project:
        from .project import show

        for x in (x for x in show(project, "student")["items"] if x["type"] == "publication"):
            ask.append(f"The project lists the publication '{x.get('title')}' with status '{x.get('status')}'. Add it if it is yours.")
    validate(rec, "career")
    write_atomic(p, json.dumps(clean(rec), indent=2, ensure_ascii=False))
    return {"file": str(p), "publications": len(rec["publications"]), "to_decide": ask, "note": "A DOI was taken as a sign of publication. Preprints have DOIs too: correct their status. Then run career check --online."}

