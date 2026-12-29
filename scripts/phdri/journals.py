"""Journal matching and an evidence-based check for suspicious journals.

No blacklist is used. Each verdict rests on dated evidence with a source that anyone can open.
"""
from __future__ import annotations

import datetime as dt
import math
import re
from collections import Counter

from .common import PhdriError, norm_text

_STOP = set("a an and are as at be been but by can for from has have in into is it its may more most of on or our such than that the their these this those to use used using was we were which will with within "
            "study studies paper research result results method methods analysis approach based new show shows present proposed data between both also not however journal article articles publishes published international "
            "original review reviews all including areas field fields related aims scope covers topics work works".split())


def _terms(text: str) -> Counter:
    words = [w for w in norm_text(text).split() if len(w) > 2 and w not in _STOP and not w.isdigit()]
    stem = lambda w: re.sub(r"(ies)$", "y", w) if w.endswith("ies") and len(w) > 5 else re.sub(r"(?<!s)s$", "", w) if len(w) > 4 else w
    words = [stem(w) for w in words]
    return Counter(words) + Counter(f"{a} {b}" for a, b in zip(words, words[1:]))


def match(abstract: str, journals: list[dict]) -> dict:
    """Rank journals by the terms their scope shares with the abstract. journals: [{"name", "scope", ...}]"""
    if len((abstract or "").split()) < 20:
        raise PhdriError("invalid_input", "Give an abstract of at least 20 words.")
    if not journals:
        raise PhdriError("invalid_input", "Give a list of candidate journals with their published aims and scope.", "Copy each scope from the journal's own site.")
    a, out, no_scope = _terms(abstract), [], []
    scopes = []
    for j in journals:
        if not j.get("name"):
            raise PhdriError("invalid_input", "Each journal needs a name.")
        if len((j.get("scope") or "").split()) < 5:
            no_scope.append(j["name"])
        else:
            scopes.append((j, _terms(j["scope"])))
    n = len(scopes)
    df = Counter(t for _, s in scopes for t in s)
    w = lambda t: (1 + math.log((1 + n) / (1 + df[t]))) * (2 if " " in t else 1)
    total = math.sqrt(sum((w(t) * math.log1p(c)) ** 2 for t, c in a.items()))
    for j, s in scopes:
        shared = a.keys() & s.keys()
        norm = math.sqrt(sum((w(t) * math.log1p(c)) ** 2 for t, c in s.items()))
        score = sum(w(t) ** 2 * math.log1p(a[t]) * math.log1p(s[t]) for t in shared) / (total * norm) if norm else 0
        out.append({"journal": j["name"], "overlap_score": round(score, 3), "shared_terms": sorted(shared, key=lambda t: -w(t) * a[t])[:12],
                    **{k: v for k, v in j.items() if k not in ("name", "scope")}})
    out.sort(key=lambda x: -x["overlap_score"])
    return {"ranking": out, "not_ranked_scope_missing_or_too_short": no_scope,
            "note": "The score counts words shared with the published scope. It does not measure quality or the chance of acceptance. Read recent issues, and check article type, method fit, fees and time to decision."}


def valid_issn(issn) -> bool:
    m = re.fullmatch(r"(\d{4})-?(\d{3})([\dXx])", str(issn or "").strip())
    if not m:
        return False
    d = m[1] + m[2]
    c = (11 - sum(int(x) * w for x, w in zip(d, range(8, 1, -1))) % 11) % 11
    return m[3].upper() == ("X" if c == 10 else str(c))


# id: (question, answer that is a concern, weight, where to check). Weight 0: a point in favour only.
CHECKS = {
    "issn_registered": ("Is the ISSN registered to this title?", "no", 2, "portal.issn.org"),
    "publisher_identified": ("Is the publisher named, with a verifiable address?", "no", 2, "the journal's site and an independent source"),
    "editors_verified": ("Do listed editors confirm the role on their own institutional pages?", "no", 3, "the editors' university pages"),
    "peer_review_described": ("Is the peer-review process described?", "no", 2, "the journal's site"),
    "fees_transparent": ("Are all fees stated before submission?", "no", 2, "the journal's site"),
    "index_claims_verified": ("Do claimed indexes list the journal on their own sites?", "no", 3, "Scopus Sources, Master Journal List, PubMed's NLM Catalog"),
    "doaj_listed": ("If open access, is it in DOAJ?", "no", 0, "doaj.org"),
    "cope_member": ("Is the journal or publisher a COPE member?", "no", 0, "publicationethics.org"),
    "scope_coherent": ("Is the scope coherent, not a list of unrelated fields?", "no", 1, "the journal's site and recent issues"),
    "archive_policy": ("Is there a digital preservation arrangement?", "no", 1, "the journal's site or the Keepers Registry"),
    "metrics_genuine": ("Do quoted metrics come from their real provider?", "no", 3, "Journal Citation Reports, Scopus"),
    "unsolicited_pressure": ("Did it send flattering or urgent unsolicited requests?", "yes", 1, "the message received"),
    "rapid_acceptance_promise": ("Does it promise acceptance or review within days?", "yes", 3, "the journal's site or message"),
    "title_imitates": ("Does the title or site imitate an established journal?", "yes", 3, "the established journal's own site"),
}


def assess(evidence: dict) -> dict:
    """evidence: {"journal": name, "issn": optional, "checks": [{"id": check, "answer": yes|no|unknown, "source": url, "checked_on": YYYY-MM-DD, "note": optional}]}"""
    if not evidence.get("journal"):
        raise PhdriError("invalid_input", "Give the journal's name.")
    checks = evidence.get("checks") or {}
    if isinstance(checks, list):
        ids = [c.get("id") if isinstance(c, dict) else None for c in checks]
        if None in ids or len(set(ids)) < len(ids):
            raise PhdriError("invalid_input", "Each check needs its own 'id', used once.", "Use: " + ", ".join(CHECKS))
        checks = {c["id"]: c for c in checks}
    bad = set(checks) - set(CHECKS)
    if bad:
        raise PhdriError("invalid_input", f"Unknown check(s): {sorted(bad)}", "Use: " + ", ".join(CHECKS))
    concerns, favour, open_, rejected = [], [], [], []
    for k, (question, worry, weight, where) in CHECKS.items():
        c = checks.get(k) or {"answer": "unknown"}
        ans = c.get("answer")
        ans = {True: "yes", False: "no"}.get(ans, ans)
        if ans not in ("yes", "no", "unknown"):
            raise PhdriError("invalid_input", f"{k}: the answer must be yes, no or unknown.")
        if ans != "unknown":
            why = _evidence_problem(c)
            if why:
                rejected.append({"check": k, "reason": why})
                ans = "unknown"
        if ans == "unknown":
            open_.append({"check": k, "question": question, "where": where})
            continue
        item = {"check": k, "question": question, "answer": ans, "source": c["source"], "checked_on": c["checked_on"], **({"note": c["note"]} if c.get("note") else {})}
        if ans != worry:
            favour.append(item)
        elif weight:
            concerns.append({**item, "weight": weight})
        else:
            item["note"] = (item.get("note", "") + " Not being listed is not a warning sign in itself; many sound journals are not.").strip()
            favour_neutral = item
            concerns.append({**favour_neutral, "weight": 0})
    issn, issn_note = evidence.get("issn"), None
    if issn and not valid_issn(issn):
        issn_note = f"ISSN {issn} fails its check digit: it is mistyped or not real. Check it at portal.issn.org."
    real = [c for c in concerns if c["weight"]]
    strong, score, done = sum(c["weight"] == 3 for c in real), sum(c["weight"] for c in real), len(CHECKS) - len(open_)
    if len(real) >= 2 and strong >= 1 and score >= 5 or len(real) >= 4:
        verdict = "serious_concerns"
    elif real:
        verdict = "caution"
    elif done < 6 or not {f["check"] for f in favour} & {"index_claims_verified", "editors_verified"}:
        verdict = "insufficient_evidence"
    else:
        verdict = "no_concerns_found"
    if issn_note and verdict in ("no_concerns_found", "insufficient_evidence"):
        verdict = "caution"
    return {"journal": evidence["journal"], "verdict": verdict, "concerns": sorted(concerns, key=lambda c: -c["weight"]), "in_favour": favour, "still_to_check": open_, "evidence_rejected": rejected,
            "issn_note": issn_note, "checks_completed": f"{done} of {len(CHECKS)}",
            "note": "This describes the evidence collected on the dates shown. It is not a finding that a journal is fraudulent, and the decision to submit is the researcher's. "
                    "New, small and regional journals can lack formal markers and still be honest. See also thinkchecksubmit.org."}


def _evidence_problem(c: dict) -> str | None:
    if not re.match(r"https?://\S+\.\S+|mailto:|email\b", str(c.get("source") or ""), re.I):
        return "no source link (use 'email' for a message received)"
    try:
        d = dt.date.fromisoformat(str(c.get("checked_on")))
    except ValueError:
        return "no valid checked_on date (YYYY-MM-DD)"
    return "checked_on is in the future" if d > dt.date.today() + dt.timedelta(days=1) else None
