"""Load discipline packs and judge whether a method fits a research approach."""
from __future__ import annotations

import re

from . import ROOT
from .common import PhdriError, norm_text, read_yaml, validate

PACKS = ROOT / "disciplines"
APPROACHES = ("quantitative", "qualitative", "mixed", "experimental", "computational", "theoretical", "interpretive")
NON_STATISTICAL = ("qualitative", "theoretical", "interpretive")

# Approaches that commonly share designs, so a method from one is a reasonable option in the other.
_RELATED = {"quantitative": {"experimental", "computational"}, "experimental": {"quantitative"}, "computational": {"quantitative"},
            "qualitative": {"interpretive"}, "interpretive": {"qualitative"}, "theoretical": set(), "mixed": {"quantitative", "qualitative"}}

_STATISTICAL = re.compile(
    r"\b(power (analysis|calculation)|sample size (calculation|formula|justification)|hypothes[ei]s test\w*|null hypothesis|"
    r"significance test\w*|p values?|statistic(s|al)?|(t|z|f) tests?|anova|ancova|manova|regression|chi squared?|"
    r"correlation|confidence intervals?|random sampling|effect sizes?|cronbach\w*|factor analysis|structural equation\w*|"
    r"mann whitney|wilcoxon|kruskal\w*|meta analysis)\b")

_FALLBACK = {
    "quantitative": ["Validity of the measures", "Reliability", "Control of confounding", "Precision of the estimates"],
    "experimental": ["A control or comparison condition", "Replication", "Quantified uncertainty"],
    "computational": ["Verification of the code", "Validation against independent evidence", "Reproducibility"],
    "qualitative": ["Credibility", "Dependability", "Confirmability", "Transferability", "Reflexivity"],
    "interpretive": ["Command of the sources", "Coherence of the argument", "Engagement with other readings"],
    "theoretical": ["Stated assumptions", "Validity of the derivation or argument", "Significance of the result"],
    "mixed": ["Each strand judged by its own criteria", "Genuine integration of the strands"],
}

_STOPWORDS = {"a", "an", "the", "of", "and", "or", "in", "on", "for", "study", "studies", "research",
              "method", "methods", "analysis", "analyses", "design", "based"}


def list_packs() -> list[str]:
    """Ids of the packs present on disk."""
    return sorted(p.parent.name for p in PACKS.glob("*/pack.yaml"))


def load_pack(discipline: str) -> dict:
    """Load one validated pack. Only known folder names are accepted, so no path can be passed in."""
    known = list_packs()
    if discipline not in known:
        raise PhdriError("unknown_discipline", f"Unknown discipline '{discipline}'.", "Available: " + ", ".join(known))
    pack = validate(read_yaml(PACKS / discipline / "pack.yaml"), "discipline-pack")
    if pack["id"] != discipline:
        raise PhdriError("invalid_input", f"The pack in '{discipline}' carries the id '{pack['id']}'.",
                         "The id in pack.yaml must match the folder name.")
    return pack


def show(discipline: str) -> dict:
    """The pack, plus the paths of its guide, template and example workflow."""
    folder = PACKS / discipline
    pack = load_pack(discipline)
    files = {n: str(folder / f"{n}.md") for n in ("guide", "template", "workflow") if (folder / f"{n}.md").exists()}
    return {**pack, "files": files}


def setting(discipline: str, skill: str) -> dict:
    """How one of skills 21 to 34 is set for a field. Give the number or the full name of the skill."""
    pack = load_pack(discipline)
    found = [k for k in pack["skill_settings"] if k == skill or k[:2] == str(skill)]
    if not found:
        raise PhdriError("unknown_skill", f"No settings for '{skill}'.", "Settings exist for: " + ", ".join(pack["skill_settings"]))
    return {"discipline": discipline, "skill": found[0], **pack["skill_settings"][found[0]], "ethics": pack["ethics"] if found[0][:2] in ("21", "22", "23") else None,
            "note": "Common practice in the field. The rules of the institution, funder and country come first."}


def _words(s: str) -> list[str]:
    return norm_text(re.sub(r"[\u2019']s\b", "", s or "").replace("randomized", "randomised")).split()


def _stems(words) -> set:
    return {w[:-1] if w.endswith("s") and len(w) > 4 else w for w in words} - _STOPWORDS


def _find(pack: dict, method: str) -> dict | None:
    """Match an id or name exactly, else the entry that shares every content word of the shorter phrase."""
    want = _words(method)
    if not want:
        return None
    for m in pack["methodologies"]:
        if want in (_words(m["id"]), _words(m["name"])):
            return m
    w = _stems(want)
    if not w:
        return None
    best, score = None, 0.0
    for m in pack["methodologies"]:
        for label in (m["id"], m["name"]):
            s = _stems(_words(label))
            common = w & s
            if s and common and (common == w or common == s):
                ratio = len(common) / len(w | s)
                if ratio > score:
                    best, score = m, ratio
    return best


def _criteria(pack: dict, approach: str) -> list[str]:
    criteria = pack["evaluation_criteria"]
    if approach in criteria:
        return criteria[approach]
    if approach != "mixed":
        for other in _RELATED[approach]:
            if other in criteria:
                return criteria[other]
    return _FALLBACK[approach]


def fit(discipline: str, approach: str, method: str | None = None) -> dict:
    """Judge a method against an approach in one discipline. Advice only: the researcher decides."""
    pack = load_pack(discipline)
    approach = (approach or "").strip().lower()
    if approach not in APPROACHES:
        raise PhdriError("unknown_approach", f"Unknown approach '{approach}'.", "Use one of: " + ", ".join(APPROACHES))

    suited = [m for m in pack["methodologies"] if approach in m["approaches"]]
    if approach == "mixed":
        suited += [m for m in pack["methodologies"] if m not in suited and {"quantitative", "qualitative"} & set(m["approaches"])]

    out = {"discipline": discipline, "discipline_name": pack["name"], "approach": approach, "method": method,
           "matched": None, "verdict": "fits", "reasons": [], "alternatives": [m["name"] for m in suited][:6],
           "criteria": _criteria(pack, approach), "do_not_impose": pack["do_not_impose"],
           "note": "Guidance from this pack, not a ruling. The supervisor and the examining community decide."}

    if not (method or "").strip():
        if approach in pack["default_approaches"]:
            out["reasons"].append(f"A {approach} approach is well established in {pack['name']}.")
        elif suited:
            out["verdict"] = "possible"
            out["reasons"].append(f"A {approach} approach is less usual in {pack['name']}, but the pack lists designs for it. "
                                  "Justify the choice from the research question.")
        else:
            out["verdict"] = "possible"
            out["reasons"].append(f"This pack lists no {approach} design for {pack['name']}. That does not rule it out: "
                                  "cite precedents in the field and agree it with the supervisor.")
        return out

    matched = _find(pack, method)
    statistical = bool(_STATISTICAL.search(" ".join(_words(method))))

    if statistical and approach in NON_STATISTICAL and not (matched and approach in matched["approaches"]):
        out["verdict"] = "mismatch"
        out["reasons"] = [
            f"'{method}' is a statistical procedure. A {approach} study does not draw statistical inferences, "
            "so this is neither required of it nor a sign of rigour in it.",
            f"Judge the work by the {approach} criteria listed here instead.",
            "If the question genuinely calls for estimation or testing, change the approach to quantitative or mixed openly, "
            "rather than attaching statistics to a design that cannot support them.",
        ]
        return out

    if matched is None:
        if statistical:
            out["verdict"] = "possible"
            out["reasons"] = [f"'{method}' is an analytical procedure rather than a whole design. It can serve a {approach} study "
                              "when the question and the data suit it.", "Check its assumptions against the data before relying on it."]
            return out
        out["verdict"] = "unknown_method"
        out["reasons"] = [f"'{method}' is not listed in the {pack['name']} pack.",
                          "This is not a rejection. Assess it from the methods literature of the field, and ask what it would "
                          "let the researcher claim, and what it would leave open."]
        return out

    out["matched"] = matched["name"]
    if matched.get("reporting_guideline"):
        out["reporting_guideline"] = matched["reporting_guideline"]
    conditions = [f"Suitable when: {matched['when']}", f"Avoid when: {matched['avoid_when']}"]

    if approach in matched["approaches"]:
        out["reasons"] = [f"{matched['name']} is an established {approach} design in {pack['name']}.", *conditions]
    elif approach == "mixed" and {"quantitative", "qualitative"} & set(matched["approaches"]):
        out["verdict"] = "possible"
        out["reasons"] = [f"{matched['name']} can form one strand of a mixed design. Plan the other strand and say where and how "
                          "the two are integrated.", *conditions]
    else:
        listed = " or ".join(matched["approaches"])
        out["verdict"] = "mismatch"
        out["reasons"] = [f"{matched['name']} is used in this field as a {listed} design, not a {approach} one.",
                          f"On its own it would not produce the kind of evidence a {approach} question is judged by.",
                          "Either change the approach openly, or choose one of the alternatives listed here.", *conditions]

    out["alternatives"] = [a for a in out["alternatives"] if a != matched["name"]]
    return out
