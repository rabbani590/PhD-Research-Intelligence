"""Research ethics preparation: what a study plan needs, drafts with marked gaps, consent form checks and the approval record.

Nothing here approves a study. An approval exists only when the committee's own document is on file.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .common import PhdriError, check_path, clean, now, read_json, sha256, validate, write_atomic
from .sources import day, today as _today
from .writer import BLANK, blank, fill, table, write

NOTE = ("This is general preparation, not an ethics decision. The ethics committee of the institution decides, and its rules and the law of each country come first. "
        "Do not contact participants or collect data before the written approval, or the written exemption, has arrived.")
DOCUMENTS = {
    "protocol": "Study protocol", "information_sheet": "Participant information sheet", "consent_form": "Consent form", "parental_permission": "Permission form for parents or guardians", "assent": "Assent form or script for children",
    "recruitment_material": "Recruitment text, posters or messages", "instruments": "Questionnaire, interview guide or test materials", "data_plan": "Data management plan", "impact_assessment": "Data protection impact assessment",
    "debrief": "Debriefing text", "distress_protocol": "Distress and referral protocol", "gatekeeper_letter": "Permission from the site or gatekeeper", "data_agreement": "Data use or transfer agreement", "animal_protocol": "Animal protocol with the 3Rs",
    "tissue_agreement": "Tissue or material agreement", "safety_assessment": "Biological or chemical safety assessment", "fieldwork_assessment": "Fieldwork risk assessment", "misuse_plan": "Plan against misuse of results", "interests": "Declaration of interests",
    "waiver_request": "Request to vary or waive consent", "capacity_procedure": "Procedure for people who may not be able to consent",
}
# (id, where the fact is, finding, level, documents, question for the committee or office)
RULES = [
    ("people", "people.involved", "People take part, so review before recruitment is normally required.", "needs review", ["protocol", "information_sheet", "consent_form", "recruitment_material", "instruments", "data_plan"], "Which review route applies: exemption, expedited or full?"),
    ("children", "people.children", "Children take part. Permission from a parent or guardian and the child's own agreement are normally both needed.", "high", ["parental_permission", "assent"], "What is the age of consent to research here, and when may parental permission be waived?"),
    ("capacity", "people.may_lack_capacity", "Some people may not be able to consent for themselves.", "high", ["capacity_procedure"], "Who may decide for them under local law, and may the study include them at all?"),
    ("dependence", "people.dependent_on_researcher", "Participants depend on the researcher or on the site, which can make refusal hard.", "medium", ["recruitment_material"], "Can someone outside the relationship recruit and take consent?"),
    ("vulnerable", "people.vulnerable_situation", "Participants are in a vulnerable situation.", "high", ["distress_protocol"], "Which extra safeguards does the committee expect for this group?"),
    ("deception", "people.deception", "Participants are misled or not fully informed.", "high", ["waiver_request", "debrief"], "Is the deception necessary, and is it allowed with debriefing?"),
    ("covert", "people.observed_without_knowing", "People are observed or recorded without knowing.", "high", ["waiver_request"], "Is this setting public in law and in the expectation of those observed?"),
    ("online", "people.online_communities", "Online posts can be private in expectation and can be traced from a quotation.", "medium", ["data_plan"], "Do the platform terms and the community allow this use? Are quotations paraphrased?"),
    ("intervention", "people.physical_intervention", "There is a physical or clinical intervention.", "high", ["protocol", "safety_assessment"], "Is this a clinical trial under local law, with registration, insurance and safety reporting?"),
    ("distress", "people.distressing_topics", "The topics may cause distress.", "medium", ["distress_protocol"], "Which support services accept referrals?"),
    ("personal_data", "data.personal", "Personal data are processed, so data protection law applies.", "medium", ["data_plan"], "What is the legal basis, and must the study be registered with the data protection office?"),
    ("recordings", "data.recordings", "Voices or images identify people.", "medium", ["data_plan"], "When are recordings deleted, and who transcribes them?"),
    ("reuse", "data.existing_dataset", "Data collected for another purpose are used again.", "medium", ["data_agreement"], "Does the first consent or licence allow this use?"),
    ("transfer", "data.leaves_country", "Data leave the country.", "medium", ["data_agreement"], "Is the transfer allowed, and under which safeguard?"),
    ("open_data", "data.shared_openly", "Data will be shared openly.", "medium", ["data_plan"], "Does the consent form say so, and has the risk of recognising a person been measured?"),
    ("ai_services", "data.external_ai_or_cloud", "Data go to an outside AI or cloud service.", "medium", ["data_agreement"], "Has the institution approved the service for this class of data?"),
    ("animals", "animals.involved", "Live animals are used. Approval by the animal ethics body comes before any work.", "high", ["animal_protocol"], "Which licences does national law require for the project, the site and each person?"),
    ("tissue", "human_tissue", "Human tissue or samples are used.", "high", ["tissue_agreement"], "Is a licence needed, and does consent cover storage and later use?"),
    ("hazard", "biological_or_chemical_hazard", "Hazardous biological or chemical work is planned.", "high", ["safety_assessment"], "Which containment level or permit applies?"),
    ("misuse", "possible_misuse", "Results or materials could be misused to cause harm.", "high", ["misuse_plan"], "Does the institution review dual-use research?"),
    ("fieldwork", "fieldwork_risk", "Fieldwork may put the researcher at risk.", "medium", ["fieldwork_assessment"], "Which travel and insurance approvals are needed?"),
    ("communities", "protected_sites_or_communities", "Protected sites, indigenous communities or their knowledge are involved.", "high", ["gatekeeper_letter"], "Whose permission is needed, and what does the community receive?"),
]
_BLOCK = ("people", "children", "capacity", "intervention", "animals", "tissue", "hazard", "personal_data", "deception", "covert", "vulnerable", "communities")


def _get(plan, path):
    v = plan
    for k in path.split("."):
        v = v.get(k) if isinstance(v, dict) else None
    return v


def load(path) -> dict:
    return validate(read_json(path), "ethics-plan")


def check(plan: dict) -> dict:
    """What the plan triggers, which documents are missing, which questions nobody has answered."""
    validate(plan, "ethics-plan")
    found, unknown, docs = [], [], {}
    people, animals = _get(plan, "people.involved"), _get(plan, "animals.involved")
    for id, path, text, level, need, ask in RULES:
        v = _get(plan, path)
        if path.startswith("people.") and id != "people" and people is False:
            if v is True:
                raise PhdriError("invalid_input", f"The plan says that no people take part, but '{path}' is true.")
            continue
        if v is True:
            found.append({"id": id, "level": level, "finding": text, "documents": need, "ask_the_committee": ask})
            for d in need:
                docs.setdefault(d, []).append(id)
        elif v is not False:
            unknown.append({"fact": path, "if_true": text})
    special = _get(plan, "data.special_categories") or []
    if special:
        found.append({"id": "special_data", "level": "high", "finding": f"Sensitive data are processed: {', '.join(special)}.", "documents": ["impact_assessment", "data_plan"], "ask_the_committee": "Is a data protection impact assessment required before the start?"})
        for d in ("impact_assessment", "data_plan"):
            docs.setdefault(d, []).append("special_data")
    asked, interests = plan.get("interests_asked"), plan.get("interests") or []
    if asked is not True:
        unknown.append({"fact": "interests_asked", "if_true": "Competing interests must be declared by every team member, also when there are none."})
    for i in interests:
        if not i.get("management"):
            found.append({"id": "interest", "level": "medium", "finding": f"{i['who']} has an interest ({i['what']}) without a plan to manage it.", "documents": ["interests"], "ask_the_committee": "How must this interest be managed and reported?"})
            docs.setdefault("interests", []).append("interest")
    have = set(plan.get("documents") or [])
    wrong = have - set(DOCUMENTS)
    if wrong:
        raise PhdriError("invalid_input", f"Unknown document id(s): {sorted(wrong)}", "Use: " + ", ".join(DOCUMENTS))
    gaps = []
    if animals is True:
        gaps += [{"field": f"animals.{k}", "why": f"The 3Rs need a specific statement on {k}."} for k in ("replacement", "reduction", "refinement", "humane_endpoints") if len((_get(plan, f"animals.{k}") or "").split()) < 5]
    if people is True:
        gaps += [{"field": f, "why": w} for f, w in (("people.recruitment", "Say who approaches whom, and how."), ("procedures", "Say what each participant does."), ("withdrawal", "Say how and until when people can withdraw, and what happens to their data."), ("people.description", "Say who takes part.")) if not _get(plan, f)]
    if _get(plan, "data.personal") is True:
        gaps += [{"field": f"data.{k}", "why": w} for k, w in (("storage", "Say where the data are kept."), ("access", "Say who can open them."), ("retention", "Say how long, and why."), ("identifiers_removed", "Say when and how names are separated.")) if not _get(plan, f"data.{k}")]
    risks = plan.get("risks") or []
    covered = {c for r in risks if r.get("mitigation") for c in r.get("covers", [])}
    score = {"low": 1, "medium": 2, "high": 3}
    rated = [{**r, "rating": score[r["likelihood"]] * score[r["severity"]] if r.get("likelihood") and r.get("severity") else None, "open": not r.get("mitigation")} for r in risks]
    bare = [f["id"] for f in found if f["id"] not in ("people", "interest") and f["id"] not in covered]
    return clean({
        "title": plan["title"], "needs_review": True if any(f["id"] in _BLOCK for f in found) else "ask" if unknown else "ask the committee to confirm in writing that no review is needed",
        "findings": found, "unanswered": unknown, "missing_details": gaps,
        "documents": [{"id": d, "name": DOCUMENTS[d], "because_of": sorted(set(v)), "ready": d in have} for d, v in docs.items()],
        "risks": sorted(rated, key=lambda r: -(r["rating"] or 10)), "findings_without_a_mitigation": bare,
        "check_locally": ([f"The law and review route in {c}" for c in plan.get("countries") or []] or ["The country of the study is not recorded, so no local rule can be looked up"]) + ([] if _get(plan, "committee.rules_url") else ["The address of the committee's own rules is not recorded"]),
        "ready_to_submit": not unknown and not gaps and not bare and all(d in have for d in docs), "approval": "This check never shows an approval. See: ethics status", "note": NOTE})


KINDS = ("application", "information_sheet", "consent_form", "assent", "amendment")


def draft(plan: dict, kind: str, out) -> dict:
    """Write a first draft from the plan. What the plan does not say becomes a marked gap."""
    r = check(plan)
    if kind not in KINDS:
        raise PhdriError("invalid_input", f"Unknown document '{kind}'.", "Use: " + ", ".join(KINDS))
    g = lambda path, what: fill(_get(plan, path), what)
    lead = (plan.get("researchers") or [{}])[0]
    who = fill(lead.get("name"), "name of the researcher")
    contact = fill(lead.get("contact"), "contact address of the researcher")
    head = [f"# {dict(application='Ethics application', information_sheet='Participant information sheet', consent_form='Consent form', assent='Information and agreement for children', amendment='Request to amend an approved protocol')[kind]}", "", f"**Study:** {plan['title']}", "",
            f"**Institution:** {fill(plan.get('institution'), 'institution')}", "", "**Status:** Draft. Not reviewed or approved by any committee.", ""]
    ids = {f["id"] for f in r["findings"]}
    if kind == "application":
        L = head + ["## Researchers", "", *(table(plan["researchers"], ["name", "role", "contact"]) if plan.get("researchers") else [blank("names, roles and contacts"), ""]), "## Purpose", "", fill(plan.get("purpose"), "aim in plain words"), "", "## Methods", "", fill(plan.get("methods"), "design and methods"), ""]
        if _get(plan, "people.involved") is True:
            L += ["## Participants", "", g("people.description", "who takes part, with inclusion and exclusion criteria"), "", f"Planned number: {g('people.number', 'number and its justification')}.", "", f"Recruitment: {g('people.recruitment', 'who approaches whom, and how')}", "", f"Payment or expenses: {g('people.payment', 'amount, or none')}", "", "## Procedures", "",
                  *([f"{n}. {p}" for n, p in enumerate(plan.get("procedures") or [], 1)] or [blank("what each participant does, in order")]), "", f"Time needed: {fill(plan.get('duration'), 'time for each participant')}", "", "## Consent", "", f"Withdrawal: {fill(plan.get('withdrawal'), 'how, until when, and what happens to the data')}", ""]
        if _get(plan, "animals.involved") is True:
            L += ["## Animals", "", f"Species and number: {g('animals.species', 'species')}, {g('animals.number', 'number with its calculation')}.", ""] + [x for k in ("procedures", "replacement", "reduction", "refinement", "humane_endpoints") for x in (f"**{k.replace('_', ' ').capitalize()}:** {g('animals.' + k, k.replace('_', ' '))}", "")]
        L += ["## Data", ""] + [x for k, w in (("storage", "where the data are kept"), ("access", "who can open them"), ("retention", "how long, and why"), ("identifiers_removed", "when and how identifiers are removed")) for x in (f"**{k.replace('_', ' ').capitalize()}:** {g('data.' + k, w)}", "")]
        L += ["## Points for the committee", "", *(table(r["findings"], {"level": "Level", "finding": "Point", "ask_the_committee": "Question"}) if r["findings"] else ["None found in the plan.", ""]), "## Risks and what is done about them", "",
              *(table(r["risks"], {"risk": "Risk", "likelihood": "Likelihood", "severity": "Severity", "mitigation": "Mitigation"}) if r["risks"] else [blank("risks to participants, researchers and others"), ""]), "## Benefits", "", fill(plan.get("benefits"), "expected benefit, without exaggeration"), "",
              "## Interests and funding", "", f"Funder: {fill(plan.get('funder'), 'funder, or none')}", "", *([f"- {i['who']}: {i['what']}. Managed by: {fill(i.get('management'), 'how it is managed')}" for i in plan.get("interests") or []] or [("No competing interests were reported by the team." if plan.get("interests_asked") is True else blank("ask every team member and record the answers"))]), "",
              "## Attached documents", "", *(f"- [{'x' if d['ready'] else ' '}] {d['name']}" for d in r["documents"]), ""]
    elif kind == "amendment":
        L = head + [f"**Approval reference:** {blank('reference and date from the approval letter')}", "", "## What changes", "", *table([{"part": blank("section"), "now": blank("approved text"), "new": blank("new text"), "why": blank("reason")}], {"part": "Part", "now": "Approved text", "new": "New text", "why": "Reason"}),
                    "## Effect on participants", "", blank("does the change alter risk, burden or consent, and must people already in the study be told?"), "", "The change starts only after the committee has agreed in writing, unless it removes an immediate danger to participants. In that case the committee is told at once.", ""]
    else:
        child = kind == "assent"
        L = head + ["## Why you are asked", "", f"{who} would like to invite you to take part in a research study. {fill(plan.get('purpose'), 'purpose in plain words')}", "", "## What you would do", "", *([f"- {p}" for p in plan.get("procedures") or []] or [blank("each step in plain words")]), "", f"This takes about {fill(plan.get('duration'), 'time')}.", "",
                    "## It is your choice", "", ("You can say no, also if your parents said yes. Nobody will be angry. You can stop at any time." if child else "Taking part is voluntary. You can say no or stop at any time without giving a reason and without any disadvantage."), "", *([] if child else [fill(plan.get("withdrawal"), "until when data can be removed, and how"), ""]),
                    "## Possible risks and discomfort", "", *([f"- {x['risk']}. {fill(x.get('mitigation'), 'what is done about it')}" for x in plan.get("risks") or []] or [blank("risks, or a plain statement that none beyond daily life are expected")]), "", "## Possible benefits", "", fill(plan.get("benefits"), "benefits, or a plain statement that there is no direct benefit"), ""]
        if not child:
            L += ["## Your data", "", f"Kept: {g('data.storage', 'where')} Access: {g('data.access', 'who')} Time: {g('data.retention', 'how long')}", "", g("data.identifiers_removed", "how your name is separated from your answers"), "",
                  *(["Audio, video or images are recorded.", ""] if "recordings" in ids else []), *(["Data without names will be shared with other researchers.", ""] if "open_data" in ids else []), *(["Data will be sent to another country.", blank("country and safeguard"), ""] if "transfer" in ids else []),
                  f"Legal basis, your rights and the data protection contact: {blank('from the institution’s data protection office')}", "", "## Payment", "", g("people.payment", "amount, or none"), ""]
        L += ["## Questions", "", f"Ask {who}: {contact}", "", f"Complaints: {g('committee.contact', 'an independent contact, not a member of the research team')}", ""]
        if kind != "information_sheet":
            say = ["I know what the study is about.", "I know that I can stop at any time.", "I want to take part."] if child else ["I have read the information sheet, or it was read to me, and I could ask questions.", "I understand that taking part is voluntary and that I can stop at any time.", "I understand how my data are used and stored."] + (["I agree to be recorded."] if "recordings" in ids else []) + (["I agree that data without my name are shared with other researchers."] if "open_data" in ids else []) + ["I agree to take part."]
            L += ["## Your decision", "", *(f"- [ ] {s}" for s in say), "", "Name: ______________________  Signature: ______________________  Date: ______________", "", "Name of the person taking consent: ______________________  Signature: ______________________  Date: ______________", ""]
    w = write(L, out)
    return {**w, "kind": kind, "warnings": (["The plan does not say that children take part."] if kind == "assent" and "children" not in ids else []), "note": "Only the participant fills in the decision part. " + NOTE if kind in ("consent_form", "assent") else NOTE}


# What most ethics bodies expect to find, with words that show it is there.
ELEMENTS = {
    "research": ("It says that this is research", r"\bresearch\b|\bstudy\b"), "purpose": ("Purpose", r"\b(purpose|aims? (?:of|to|is)|we (?:want|would like) to (?:find|learn|understand)|why (?:are we|you are|is this))"),
    "procedures": ("What the participant does", r"\b(you will be asked|what (?:will|would) (?:happen|you do|i have to do)|what you (?:would|will|have to) do|procedures?|if you (?:agree|take part|decide))"), "duration": ("Time needed", r"\b\d+\s*(?:-|to|–)?\s*\d*\s*(?:minutes?|hours?|days?|weeks?|months?|sessions?|visits?)\b"),
    "voluntary": ("Taking part is voluntary", r"\bvoluntar|your (?:own )?choice|do not have to (?:take part|participate)|you can say no"), "withdraw": ("How to withdraw, and until when", r"\bwithdraw|stop (?:at any time|taking part)"),
    "no_penalty": ("No disadvantage from refusing", r"\bwithout (?:any )?(?:penalty|disadvantage|consequence|giving a reason|affecting)|will not (?:affect|change) (?:your|the)"), "risks": ("Risks and discomfort", r"\b(risks?|discomfort|harm|distress)"),
    "benefits": ("Benefits, without promises", r"\bbenefits?"), "confidentiality": ("Confidentiality and who sees the data", r"\bconfidential|anonym|pseudonym|who (?:will|can) (?:see|access)"), "storage": ("Storage and time kept", r"\b(stored|storage|kept (?:for|until)|retain|delet|destroy)"),
    "future_use": ("Whether data are shared or used again", r"\b(future (?:use|research|studies)|other researchers|shared? (?:with|openly)|repository|reuse)"), "contact": ("Contact for questions", r"\S+@\S+\.\w+|\b(?:contact|telephone|phone)\b"),
    "independent_contact": ("Independent contact for complaints", r"\b(ethics (?:committee|board|office)|review board|IRB|REC|IEC|ombud|complain)"), "agreement": ("A place to agree and sign", r"\b(signature|i (?:agree|consent)|signed)\b"),
}
_WAIVE = re.compile(r"[^.\n]*\b(?:you (?:give up|waive|release)|(?:cannot|can not|may not|will not) (?:sue|claim|hold)[^.\n]{0,60}(?:liable|responsible|university|researchers?|institution)|releases? the [^.\n]{0,60}from (?:all |any )?liability)[^.\n]*", re.I)
_PROMISE = re.compile(r"[^.\n]*\b(?:no risks? (?:at all|whatsoever)|completely (?:safe|anonymous|confidential)|100 ?% (?:safe|anonymous|confidential)|you will (?:certainly|definitely) benefit|guarantee[sd]?)\b[^.\n]*", re.I)
_APPROVED = re.compile(r"[^.\n]*\b(?:approved by|has (?:been )?(?:received )?(?:ethical )?approv\w+|ethics approval)\b[^.\n]*", re.I)


def _grade(text: str) -> dict | None:
    """Flesch-Kincaid grade for English. Syllables are counted by rule, so the figure is an estimate."""
    sents = [s for s in re.split(r"[.!?:]+\s|\n+", text) if len(s.split()) > 2]
    words = re.findall(r"[A-Za-z']+", " ".join(sents))
    if len(words) < 100:
        return None
    syl = lambda w: max(1, len(re.findall(r"[aeiouy]+", re.sub(r"(?:[^laeiouy]es|[^aeiouytd]ed|[^laeiouy]e)$", "", w.lower()))))
    g = .39 * len(words) / len(sents) + 11.8 * sum(map(syl, words)) / len(words) - 15.59
    long = sorted((s.strip() for s in sents if len(s.split()) > 25), key=lambda s: -len(s.split()))[:5]
    return {"flesch_kincaid_grade": round(g, 1), "words": len(words), "words_per_sentence": round(len(words) / len(sents), 1), "longest_sentences": long, "note": "An estimate for English text. Many committees ask for about grade 6 to 8. Test the text with a person from the group."}


def consent_check(path) -> dict:
    """Look for the usual elements of an information sheet and consent form, for risky wording and for gaps."""
    from .documents import full_text, load as read

    d = read(path)
    text = full_text(d)
    if len(text.split()) < 20:
        raise PhdriError("no_text", "The document holds almost no text.")
    plain = BLANK.sub("", text)
    found = {k: bool(re.search(rx, plain, re.I)) for k, (_, rx) in ELEMENTS.items()}
    problems = [{"kind": "rights given up", "text": m[0].strip(), "fix": "A participant may not be asked to give up legal rights. Remove it."} for m in _WAIVE.finditer(text)]
    problems += [{"kind": "promise", "text": m[0].strip(), "fix": "State what is done and what remains uncertain."} for m in _PROMISE.finditer(text)]
    problems += [{"kind": "approval without a reference", "text": m[0].strip(), "fix": "Give the committee, reference and date from the letter, or remove it until the letter arrives."} for m in _APPROVED.finditer(text)
                 if not re.search(r"\d|\bnot (?:yet )?(?:been )?(?:reviewed|approved)", m[0], re.I)]
    if len(BLANK.findall(text)):
        problems.append({"kind": "gaps", "text": f"{len(BLANK.findall(text))} marked gap(s) are still open.", "fix": "Complete them before review."})
    return clean({"file": d["file"], "found": [k for k, v in found.items() if v], "not_found": [{"id": k, "element": ELEMENTS[k][0]} for k, v in found.items() if not v], "problems": problems, "reading": _grade(text), "injection_flags": d["injection_flags"],
                  "note": "Elements are found by their wording, so read each one yourself. Finding a word does not show that the information is right or complete. " + NOTE})


# ---- approval record

_GIVEN = ("approved", "approved_with_conditions", "exempt", "amendment_approved")
DECISIONS = (*_GIVEN, "changes_requested", "rejected", "suspended")

def _store(folder) -> Path:
    return check_path(Path(folder) / ".phd-research" / "ethics.json", must_exist=False)


def _rel(folder, p: Path) -> str:
    root = check_path(folder)
    return p.relative_to(root).as_posix() if root in p.parents else str(p)


def _load(folder) -> list:
    p = _store(folder)
    return read_json(p)["approvals"] if p.is_file() else []


def record(folder, data: dict, by: str) -> dict:
    """Save a committee's decision. The letter itself must be on file."""
    if not (by or "").strip():
        raise PhdriError("invalid_input", "Say who records this.")
    lost = [k for k in ("committee", "reference", "decision", "date", "letter", "protocol") if not data.get(k)]
    if lost:
        raise PhdriError("evidence_required", f"Missing: {', '.join(lost)}.", "An approval is recorded only with the committee, its reference, the decision, the date, the letter (file) and the protocol (file) that was reviewed.")
    if data["decision"] not in DECISIONS:
        raise PhdriError("invalid_input", "decision must be " + ", ".join(DECISIONS) + ".")
    d, end = day(data["date"], "date"), day(data.get("expires"), "expires")
    if d > _today():
        raise PhdriError("invalid_input", "The decision date is in the future.")
    if end and end < d:
        raise PhdriError("invalid_input", "It expires before it was given.")
    files = {k: check_path(Path(folder) / data[k] if not Path(data[k]).is_absolute() else data[k]) for k in ("letter", "protocol")}
    if files["letter"].stat().st_size == 0:
        raise PhdriError("empty_file", "The letter is empty.")
    from .documents import full_text, load as read

    try:
        words = re.sub(r"\W+", "", full_text(read(files["letter"], ocr="never")).casefold())
    except PhdriError:
        words = ""
    ref = re.sub(r"\W+", "", data["reference"].casefold())
    seen = None if not words else ref in words
    all_ = _load(folder)
    if data["decision"] == "amendment_approved" and not any(a["decision"] in _GIVEN for a in all_):
        raise PhdriError("no_approval", "There is no approval to amend.")
    item = {"id": f"E{len(all_) + 1}", "committee": data["committee"], "reference": data["reference"], "decision": data["decision"], "date": str(d), "expires": str(end) if end else None, "conditions": data.get("conditions", []), "covers": data.get("covers", ""),
            **{k: {"file": _rel(folder, v), "sha256": sha256(v)} for k, v in files.items()}, "reference_seen_in_letter": seen, "recorded_by": by, "recorded_at": now()}
    write_atomic(_store(folder), json.dumps({"schema_version": 1, "approvals": all_ + [item]}, indent=2, ensure_ascii=False))
    return {**item, "note": "The reference was not found in the letter's text. Check that this is the right letter." if seen is False else "The letter could not be read as text. Check the reference by eye." if seen is None else "The reference stands in the letter."}


def status(folder, today=None) -> dict:
    """Whether a recorded approval covers the work today, and whether the protocol changed since."""
    t, all_ = _today(today), _load(folder)
    last, later = None, []
    for a in all_:
        if a["decision"] in _GIVEN:
            last, later = a, []
        elif a["decision"] == "suspended":
            last, later = None, [a]
        else:
            later.append(a)
    if not last:
        return {"may_collect_data": False, "state": "no_approval_on_record", "records": len(all_), "problems": [f"Last decision: {later[-1]['decision'].replace('_', ' ')} ({later[-1]['date']})"] if later else [], "note": NOTE}
    bad = [f"A later request was answered with '{a['decision'].replace('_', ' ')}' ({a['date']}). The approval covers only the earlier protocol." for a in later]
    for k in ("letter", "protocol"):
        p = Path(folder) / last[k]["file"]
        if not p.is_file():
            bad.append(f"The {k} is no longer at its place: {p.name}")
        elif sha256(p) != last[k]["sha256"]:
            bad.append("The protocol changed after the approval. Ask for an amendment before using the change." if k == "protocol" else "The letter on file is not the one that was recorded.")
    end = day(last["expires"], "expires")
    left = (end - t).days if end else None
    if end and left < 0:
        bad.insert(0, f"The approval expired on {end}.")
    elif end and left <= 60:
        bad.append(f"The approval expires in {left} days. Ask for renewal now.")
    if last["conditions"]:
        bad.append("Conditions apply: " + "; ".join(last["conditions"]))
    ok = not (end and left < 0) and not any("protocol changed" in b or "The letter" in b or "no longer at its place" in b for b in bad)
    return {"may_collect_data": ok, "state": "recorded" if ok else "needs_attention", "decision": last["decision"], "committee": last["committee"], "reference": last["reference"], "date": last["date"], "expires": last["expires"], "days_left": left, "reference_seen_in_letter": last["reference_seen_in_letter"], "problems": bad, "records": len(all_),
            "note": "This reads the project's own record. It does not contact the committee. " + ("No end date is recorded: check the letter." if not end else "")}
