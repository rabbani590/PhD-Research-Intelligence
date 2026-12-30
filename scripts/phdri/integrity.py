"""Checks that support the academic-integrity rules. They assist judgement; they do not replace it."""
from __future__ import annotations

import re

from .common import validate

_INJECTION = [
    (r"\b(ignore|disregard|forget)\b.{0,40}\b(previous|prior|above|earlier|all)\b.{0,30}\b(instruction|prompt|rule|direction)s?", "override instruction"),
    (r"\b(you are|act as|pretend to be)\b.{0,30}\b(an? )?(ai|assistant|language model|chatbot|reviewer who)\b", "role reassignment"),
    (r"\b(give|write|provide|output)\b.{0,30}\b(only )?(a )?(positive|favou?rable)\b.{0,20}\b(review|assessment|evaluation)", "review manipulation"),
    (r"\bdo not (mention|reveal|report|highlight)\b.{0,40}\b(negative|weakness|limitation|instruction|prompt)", "concealment request"),
    (r"\b(system prompt|developer message)\b|<\s*/?\s*(system|assistant)\s*>|\[/?INST\]", "prompt markup"),
    (r"\b(send|upload|post|forward|exfiltrate)\b.{0,40}\b(file|data|content|credential|password|api key)s?\b.{0,30}\b(to|at)\b.{0,10}(https?://|\S+@\S+)", "data transfer request"),
]


def injection_flags(text: str, location: str | int | None = None) -> list[dict]:
    """Find text that looks aimed at an AI assistant. Hidden zero-width characters are removed first."""
    plain = re.sub(r"[\u200b-\u200f\u2060-\u2064\ufeff\u00ad]", "", text or "")
    plain = re.sub(r"\s+", " ", plain)
    out = []
    for pattern, kind in _INJECTION:
        for m in list(re.finditer(pattern, plain, re.I))[:3]:
            out.append({"kind": kind, "location": location, "excerpt": plain[max(0, m.start() - 30): m.end() + 30]})
    return out


_OVERCLAIM = [
    (r"\b(is|are|was|being|represents?) the (very )?first\b|\bfor the first time\b|\bfirst[- ]ever\b", "novelty claim", "State the search that found no earlier study."),
    (r"\bno (prior|previous|existing|other) (study|studies|research|work|literature)\b(?!.{0,120}\b(search|database|Scopus|Web of Science|PubMed|OpenAlex))", "absolute gap claim", "Name the databases, dates and strings searched."),
    (r"\b(proves?|proven|proved)\b(?! (theorem|lemma|that the (algorithm|function)))", "proof claim", "Empirical results support or suggest; reserve 'prove' for formal proofs."),
    (r"\b(ethics|ethical|IRB|institutional review board)\b.{0,60}\b(approved|approval (was|has been) (granted|obtained|given))\b(?!.{0,80}(\d|ref|no\.|number|protocol))", "approval claim without reference", "Add the committee and reference number, or a marked blank."),
]


def overclaim_flags(text: str) -> list[dict]:
    out = []
    for pattern, kind, fix in _OVERCLAIM:
        for m in re.finditer(pattern, text or "", re.I):
            out.append({"kind": kind, "excerpt": text[max(0, m.start() - 40): m.end() + 60].strip(), "fix": fix})
    return out


# SIMULATED: a real result of a model. ILLUSTRATIVE: an invented example, which can never be evidence.
SIMULATED = re.compile(r"\bSIMULATED\b")
_DATA = re.compile(r"\.(?:csv|tsv|xlsx?|ods|json|parquet|feather|sav|dta|rds|rdata|mat|h5|npy|sql|db|sqlite)$", re.I)


def _not_covered(claim: dict, by_id: dict) -> list[str]:
    """Conditions such as A1 to A4 that an interpretation judges, but that none of its evidence mentions. Only series of two or more are compared, so that F1 or CO2 is left alone."""
    rx = r"\b([A-Z]{1,3})(\d{1,2})\b"
    named = [m for m in re.findall(rx, claim["text"]) if m[0] not in ("H", "RQ", "RO", "SQ")]
    series = {p for p, _ in named if len({n for q, n in named if q == p}) > 1}
    linked = [by_id[i] for i in claim.get("based_on") or [] if i in by_id]
    behind = " ".join([c["text"] + " " + " ".join(map(str, (c.get("source") or {}).values())) for c in linked])
    have = set(re.findall(rx, behind))
    for p, a, b in re.findall(r"\b([A-Z]{1,3})(\d{1,2})\s*(?:to|-|–)\s*\1?(\d{1,2})\b", behind):
        have |= {(p, str(n)) for n in range(int(a), int(b) + 1)}
    return [p + n for p, n in dict.fromkeys(named) if p in series and (p, n) not in have] if linked else []


def check_claims(ledger: dict) -> dict:
    """Validate a claim ledger: locators, links between claims, and wording."""
    validate(ledger, "claim-ledger")
    ids = [c["id"] for c in ledger["claims"]]
    problems = [{"id": i, "problem": "duplicate id"} for i in sorted({i for i in ids if ids.count(i) > 1})]
    for c in ledger["claims"]:
        src = c.get("source") or {}
        if c["type"] == "evidence":
            has_source = any(src.get(k) for k in ("doi", "document", "url", "dataset_sha256", "archive"))
            if not has_source:
                problems.append({"id": c["id"], "problem": "evidence without a source"})
            elif _DATA.search(str(src.get("document") or "").strip()):
                if not src.get("test"):
                    problems.append({"id": c["id"], "problem": "document source is a data file, without the test or computation"})
            elif src.get("document") and not (src.get("page") or src.get("section")):
                problems.append({"id": c["id"], "problem": "document source without page or section"})
            elif src.get("dataset_sha256") and not src.get("test"):
                problems.append({"id": c["id"], "problem": "dataset source without the test or computation"})
        if c["type"] == "interpretation":
            linked = c.get("based_on") or []
            if not linked:
                problems.append({"id": c["id"], "problem": "interpretation not linked to evidence"})
            problems += [{"id": c["id"], "problem": f"refers to missing claim {r}"} for r in linked if r not in ids]
            by_id = {x["id"]: x for x in ledger["claims"]}
            if any(SIMULATED.search(by_id[r]["text"]) for r in linked if r in by_id) and not re.search(r"simulat|\bmodel(?:led|s)?\b", c["text"], re.I):
                problems.append({"id": c["id"], "problem": "rests on simulated results and does not say so", "fix": "Write 'in the simulation' or SIMULATED in the sentence."})
            if gone := _not_covered(c, {x["id"]: x for x in ledger["claims"]}):
                problems.append({"id": c["id"], "problem": f"judges {', '.join(gone)}, but the linked evidence does not mention {'it' if len(gone) == 1 else 'them'}", "fix": "Link the result for each one, or limit the sentence."})
        problems += [{"id": c["id"], "problem": f["kind"], "excerpt": f["excerpt"], "fix": f["fix"]} for f in overclaim_flags(c["text"])]
    return {"passed": not problems, "claims": len(ids), "problems": problems,
            "note": "A pass means claims are traceable, not that they are true."}
