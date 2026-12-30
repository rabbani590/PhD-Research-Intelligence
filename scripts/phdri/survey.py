"""Questionnaires: wording and structure checks, codebook, printable form, content validity, scoring and pilot analysis.

A questionnaire is never valid because it was written or checked here. Validity needs people: experts, interviews, a pilot and data.
"""
from __future__ import annotations

import math
import re

from .common import PhdriError, check_path, clean, need, read_json, validate, write_table
from .writer import blank, fill, table, write

NOTE = "These checks find common faults in wording and structure. They do not make the questionnaire valid or reliable. That needs expert review, interviews about how people understand the questions, a pilot and an analysis of real answers."

_WORDING = [
    ("double_barrelled", r"\b\w+(?:ly|ed|ful|ing|ive|able|al)?\s+and\s+(?!so\b)\w+", "Asks about two things at once. Someone may agree with one and not the other.", "Split it into two questions."),
    ("leading", r"\b(?:don't you|do you not|wouldn't you|isn't it|would you agree that|do you agree that|surely|obviously|clearly|of course|as (?:everyone|we all) knows?|most (?:people|experts) (?:agree|believe|think))\b", "Pushes towards one answer.", "Ask neutrally, for example 'How good or poor is …?'"),
    ("loaded", r"\b(?:excellent|wonderful|terrible|awful|disastrous|outrageous|alarming|lazy|greedy|innocent|shameful|unfair)\b", "A strongly coloured word.", "Use a neutral word."),
    ("absolute", r"\b(?:always|never|all|none|every|only)\b", "Absolute words make most honest people disagree.", "Ask how often, with a time frame."),
    ("vague_amount", r"\b(?:often|frequently|regularly|usually|sometimes|recently|occasionally|a lot|many|several)\b", "People read this amount differently.", "Give a number or a period."),
    ("double_negative", r"\b(?:not|no|never|n't|don't|cannot)\b[^.?]*\b(?:not|no|never|without|un\w{4,}|dis\w{4,}|fail(?:ed)? to|lack)\b", "Two negatives are often misread.", "Say it positively."),
    ("assumes", r"\bhow (?:often|much|many times|satisfied) (?:do|did|are|were) you\b.{0,40}\b(?:your (?:car|children|child|spouse|wife|husband|job|smoking|drinking))\b", "Assumes something that may not be true for everyone.", "Ask first whether it applies."),
    ("hypothetical", r"\bwould you\b.*\bif\b|\bif\b.*\bwould you\b", "People predict their own behaviour poorly.", "Ask about the last time it happened."),
    ("recall", r"\b(?:in the (?:last|past) (?:year|\d+ years|12 months)|ever in your life|over your lifetime)\b", "Long recall is unreliable for ordinary events.", "Use a shorter period, or a landmark date."),
]
_SPLIT_OK = re.compile(r"\b(?:health and safety|research and development|terms and conditions|friends and family|family and friends|profit and loss|bed and breakfast|ups and downs|pros and cons|more and more|again and again|between .+ and|and/or|water and sanitation|terms of|science and technology)\b", re.I)
_NEUTRAL = re.compile(r"neither|neutral|undecided|no opinion|mixed", re.I)
_DK = re.compile(r"don.t know|not applicable|prefer not|cannot say|not sure|\bn/?a\b", re.I)
_NEG = re.compile(r"\b(?:strongly |somewhat |slightly |mostly |very |fairly |quite |completely |totally |extremely )?(?:disagree|dissatisfied|unsatisfied|poor|bad|unlikely|unimportant|difficult|not |never|rarely|worse|negative|low|unhappy|uncomfortable|ineffective|untrue)", re.I)
_POS = re.compile(r"\b(?:agree|satisfied|good|excellent|likely|important|easy|always|often|better|positive|high|happy|comfortable|effective|true)\b", re.I)


def load(path) -> dict:
    return validate(read_json(path), "questionnaire")


def _ids(q):
    ids = [i["id"] for i in q["items"]]
    twice = sorted({i for i in ids if ids.count(i) > 1})
    if twice:
        raise PhdriError("invalid_input", f"Repeated item id(s): {twice}")
    cons, ques, secs = ({x["id"]: x for x in q.get(k, [])} for k in ("constructs", "questions", "sections"))
    for i in q["items"]:
        for k, known in (("construct", cons), ("section", secs)):
            if i.get(k) and i[k] not in known:
                raise PhdriError("invalid_input", f"{i['id']} names the {k} '{i[k]}', which is not defined.")
        for a in i.get("answers", []):
            if a not in ques:
                raise PhdriError("invalid_input", f"{i['id']} names the research question '{a}', which is not defined.")
    for c in cons.values():
        for a in c.get("answers", []):
            if a not in ques:
                raise PhdriError("invalid_input", f"Construct {c['id']} names the research question '{a}', which is not defined.")
    return cons, ques, secs


def _wording(i) -> list[dict]:
    t, out = i["text"], []
    for kind, rx, why, fix in _WORDING:
        for m in re.finditer(rx, t, re.I):
            if kind == "double_barrelled" and (_SPLIT_OK.search(t) or i["type"] == "open" or re.search(r"\b(?:age|date|time|name|place|day|month) and\b", m[0], re.I)):
                continue
            if kind == "vague_amount" and (re.search(r"\bhow\s*$", t[:m.start()], re.I)):
                continue
            if kind == "absolute" and re.search(r"\b(?:at|not|if|select|tick|choose|mark) $", t[:m.start()], re.I):
                continue
            out.append({"item": i["id"], "kind": kind, "found": m[0], "why": why, "fix": fix})
            break
    n = len(t.split())
    if n > 25:
        out.append({"item": i["id"], "kind": "long", "found": f"{n} words", "why": "Long questions are read badly.", "fix": "Cut it to about 20 words, or move the explanation above."})
    return out


def _options(i) -> list[dict]:
    o, out = i.get("options") or [], []
    say = lambda kind, why, fix: out.append({"item": i["id"], "kind": kind, "found": "; ".join(o), "why": why, "fix": fix})
    if i["type"] in ("likert", "single", "multiple") and len(o) < 2:
        raise PhdriError("invalid_input", f"{i['id']} needs answer options.")
    if len({x.strip().casefold() for x in o}) < len(o):
        say("repeated_option", "Two options are the same.", "Remove one.")
    if i["type"] == "likert":
        core = [x for x in o if not _DK.search(x)]
        neg, neutral = [x for x in core if _NEG.search(x)], [x for x in core if _NEUTRAL.search(x)]
        pos = [x for x in core if x not in neg and x not in neutral and _POS.search(x)]
        if neg and pos and len(neg) != len(pos) and len(neg) + len(pos) + len(neutral) == len(core) and not re.search(r"never|always|often|rarely", " ".join(core), re.I):
            say("unbalanced", f"{len(pos)} positive and {len(neg)} negative options.", "Give the same number on each side.")
        if len(core) < 4 or len(core) > 9:
            say("scale_length", f"{len(core)} points.", "Five or seven points suit most attitude items.")
        if any(_DK.search(x) for x in o[:-1]):
            say("dont_know_inside", "'Don't know' stands inside the scale and would be coded as an amount.", "Put it last and code it as missing.")
    if i["type"] == "single":
        spans = [tuple(map(float, m.groups())) for x in o if (m := re.fullmatch(r"\s*\D{0,3}(\d+(?:\.\d+)?)\s*(?:-|–|to)\s*(\d+(?:\.\d+)?)\D*", x))]
        for a, b in zip(spans, spans[1:]):
            if b[0] <= a[1]:
                say("overlap", f"{a[1]:g} fits two options.", "Start each range after the last one ends.")
                break
            if b[0] - a[1] > 1:
                say("hole", f"Nothing fits between {a[1]:g} and {b[0]:g}.", "Close the hole.")
                break
        if len(o) > 2 and not spans and not re.search(r"\bother\b|none|prefer not|don.t know|not applicable", " ".join(o), re.I) and not (_NEG.search(" ".join(o)) and _POS.search(" ".join(o))):
            say("no_way_out", "People whose answer is not listed cannot answer honestly.", "Add 'Other' or 'None of these', if the list may be incomplete.")
    return out


def check(q: dict) -> dict:
    """Go through wording, answer options, order, skips and the link to constructs and research questions."""
    validate(q, "questionnaire")
    cons, ques, secs = _ids(q)
    items = q["items"]
    out = [p for i in items for p in _wording(i) + _options(i)]
    say = lambda item, kind, why, fix: out.append({"item": item, "kind": kind, "found": None, "why": why, "fix": fix})
    by = {c: [i for i in items if i.get("construct") == c] for c in cons}
    for c, d in cons.items():
        n = len(by[c])
        if not d.get("definition"):
            say(c, "undefined_construct", "Without a definition nobody can judge whether the items fit.", "Define it from the literature.")
        if n == 0:
            say(c, "no_items", "No item measures this construct.", "Write items, or remove it.")
        elif n < 3 and not d.get("single_item"):
            say(c, "few_items", f"{n} item(s) cannot show internal consistency well.", "Write at least three to five, expecting to lose some in the pilot.")
        if d.get("origin") in ("existing", "adapted"):
            if not d.get("reference"):
                say(c, "no_source", "The source of the instrument is not given.", "Cite the original.")
            if not d.get("permission"):
                say(c, "no_permission", "It is not recorded whether the instrument may be used.", "Check the licence or ask the owner.")
        if d.get("origin") == "adapted":
            say(c, "adapted", "Changed or translated wording loses the evidence for the original version.", "Test it again and report the changes.")
        lik = [tuple(i["options"]) for i in by[c] if i["type"] == "likert"]
        if len({len(x) for x in lik}) > 1:
            say(c, "mixed_scales", "Items of one construct have different numbers of points.", "Use one scale, or do not add them up.")
        if len(lik) >= 4 and not any(i.get("reverse") for i in by[c]):
            say(c, "one_direction", "All items point the same way, so agreeing with everything goes unseen.", "Consider an attention item or a few clearly worded reversed items.")
    served = {a for i in items for a in i.get("answers", [])} | {a for c in cons.values() if by[c["id"]] for a in c.get("answers", [])}
    for k in ques:
        if k not in served:
            say(k, "question_not_served", "No item gives data for this research question.", "Add items, or answer it another way.")
    idle = [i["id"] for i in items if not i.get("construct") and not i.get("answers") and not i.get("demographic")]
    for k in idle:
        say(k, "no_purpose", "The item serves no construct, research question or description of the sample.", "Remove it, or say what it is for.")
    order = {i["id"]: n for n, i in enumerate(items)}
    for n, i in enumerate(items):
        a = i.get("ask_if")
        if a:
            if a["item"] not in order:
                raise PhdriError("invalid_input", f"{i['id']} depends on '{a['item']}', which does not exist.")
            if order[a["item"]] >= n:
                say(i["id"], "skip_order", f"It depends on {a['item']}, which comes later.", "Move it.")
            opts = items[order[a["item"]]].get("options")
            if opts and set(map(str, a["in"])) - set(opts):
                say(i["id"], "skip_value", f"{sorted(set(map(str, a['in'])) - set(opts))} is not an option of {a['item']}.", "Correct the condition.")
        if i.get("sensitive"):
            if n < len(items) / 3 and len(items) > 5:
                say(i["id"], "sensitive_early", "A sensitive question near the start makes people stop.", "Move it towards the end.")
            if i.get("required") and not any(re.search("prefer not", x, re.I) for x in i.get("options", [])):
                say(i["id"], "sensitive_forced", "People must be able to pass over a sensitive question.", "Make it optional, or add 'Prefer not to say'.")
        if i["type"] == "number" and i.get("minimum") is None and i.get("maximum") is None:
            say(i["id"], "no_range", "Impossible numbers will not be caught.", "Give a lowest and highest value.")
    if not q.get("introduction"):
        say(None, "no_introduction", "People need to know the purpose, the time and that it is voluntary.", "Write an introduction that matches the ethics approval.")
    secs_ = sum({"likert": 7.5, "single": 9, "multiple": 14, "number": 9, "date": 10, "open": 45}[i["type"]] * (1.4 if q.get("mode") in ("telephone", "face_to_face") else 1) for i in items)
    return clean({"title": q["title"], "items": len(items), "problems": out, "by_kind": {k: sum(p["kind"] == k for p in out) for k in dict.fromkeys(p["kind"] for p in out)},
                  "constructs": {c: {"items": [i["id"] for i in by[c]], "reversed": [i["id"] for i in by[c] if i.get("reverse")]} for c in cons}, "estimated_minutes": round(secs_ / 60, 1), "estimate_basis": "Rough allowance for each type of question. Measure the real time in the pilot.",
                  "validated": False, "note": NOTE})


def codebook(q: dict, out=None, collect=None) -> dict:
    """Variable names, codes and missing values; optionally an empty table for the answers."""
    validate(q, "questionnaire")
    cons, _, _ = _ids(q)
    rows = []
    for i in q["items"]:
        c = cons.get(i.get("construct"))
        base = {"question": i["text"], "type": i["type"], "measures": c["name"] if c else "sample description" if i.get("demographic") else "; ".join(i.get("answers", [])) or None, "reversed": "yes" if i.get("reverse") else "no",
                "asked_if": f"{i['ask_if']['item']} is {' or '.join(map(str, i['ask_if']['in']))}" if i.get("ask_if") else "always"}
        core = [x for x in i.get("options", []) if not _DK.search(x)]
        codes = {str(n): x for n, x in enumerate(core, 1)} | {str(-7 - n): x for n, x in enumerate(x for x in i.get("options", []) if _DK.search(x))}
        if i["type"] == "multiple":
            rows += [{"variable": f"{i['id']}_{n}", **base, "codes": f"1 = {x}; 0 = not chosen", "range": "0 to 1"} for n, x in enumerate(i["options"], 1)]
        else:
            rows.append({"variable": i["id"], **base, "codes": "; ".join(f"{k} = {v}" for k, v in codes.items()) or ("text" if i["type"] == "open" else "YYYY-MM-DD" if i["type"] == "date" else i.get("unit") or "number"),
                         "range": f"1 to {len(core)}" if core else " to ".join(str(i.get(k, "?")) for k in ("minimum", "maximum")) if i["type"] == "number" else None})
    r = {"variables": rows, "missing": "Leave a cell empty when a question was not answered. Negative codes mark 'don't know' and similar answers and are treated as missing in scores."}
    if out:
        r["file"] = str(write_table(rows, out))
    if collect:
        p = check_path(collect, must_exist=False)
        if p.exists():
            raise PhdriError("would_overwrite", f"'{p.name}' already exists.", "It may hold answers. Choose a new name.")
        r["collection_file"] = str(write_table([], p, ["respondent", *(x["variable"] for x in rows)]))
    return r


def form(q: dict, out) -> dict:
    """The questionnaire as a document to review, print or copy into survey software."""
    validate(q, "questionnaire")
    _, _, secs = _ids(q)
    L, cur, n = [f"# {q['title']}", "", fill(q.get("introduction"), "who asks, why, how long it takes, that it is voluntary, how data are used, contact, ethics reference"), ""], None, 0
    for i in q["items"]:
        if i.get("section") and i["section"] != cur:
            cur = i["section"]
            L += [f"## {secs[cur]['title']}", "", *([secs[cur]["instruction"], ""] if secs[cur].get("instruction") else [])]
        n += 1
        a = i.get("ask_if")
        L += [f"**{n}. {i['text']}**" + (f" ({i['unit']})" if i.get("unit") else ""), "", *([f"Only if your answer to '{next(x['text'] for x in q['items'] if x['id'] == a['item'])}' was: {' or '.join(map(str, a['in']))}.", ""] if a else [])]
        L += ["Choose all that apply.", ""] if i["type"] == "multiple" else []
        L += [f"- [ ] {o}" for o in i["options"]] if i.get("options") else ["________________________________________"]
        L.append("")
    r = write(L + ["Thank you for your time.", ""], out)
    return {**r, "questions": n, "note": NOTE}


def content_validity(data: dict) -> dict:
    """Content validity from experts' ratings: I-CVI with kappa corrected for chance, S-CVI and Lawshe's ratio.

    data: {"relevance": {"item": [1-4 per expert]}, "essential": {"item": [true, false, …]}}"""
    rel, ess = data.get("relevance") or {}, data.get("essential") or {}
    if not rel and not ess:
        raise PhdriError("invalid_input", "Give 'relevance' (1 to 4 from each expert) or 'essential' (true or false) for each item.")
    out = {}
    for name, block in (("relevance", rel), ("essential", ess)):
        sizes = {len(v) for v in block.values()}
        if block and (len(sizes) != 1 or min(sizes) < 3):
            raise PhdriError("invalid_input", f"'{name}': every item needs a rating from the same experts, and at least three of them.")
    if rel:
        if any(not isinstance(x, int) or isinstance(x, bool) or x not in (1, 2, 3, 4) for v in rel.values() for x in v):
            raise PhdriError("invalid_input", "Relevance ratings run from 1 (not relevant) to 4 (highly relevant).")
        n, rows = len(next(iter(rel.values()))), []
        for k, v in rel.items():
            a = sum(x >= 3 for x in v)
            i, pc = a / n, math.comb(n, a) * .5 ** n
            kap = (i - pc) / (1 - pc)
            rows.append({"item": k, "i_cvi": i, "kappa": kap, "rating": "excellent" if kap > .74 else "good" if kap >= .6 else "fair" if kap >= .4 else "poor", "keep": i >= (1 if n <= 5 else .78)})
        out |= {"experts": n, "items": rows, "s_cvi_average": sum(r["i_cvi"] for r in rows) / len(rows), "s_cvi_universal": sum(r["i_cvi"] == 1 for r in rows) / len(rows), "revise": [r["item"] for r in rows if not r["keep"]],
                "rule": "I-CVI of 1.00 with up to five experts, at least 0.78 with six or more (Lynn 1986; Polit, Beck and Owen 2007). S-CVI average of 0.90 or more is commonly asked for."}
    if ess:
        n = len(next(iter(ess.values())))
        need_ = next(k for k in range(n // 2 + 1, n + 2) if k > n or sum(math.comb(n, j) for j in range(k, n + 1)) / 2 ** n <= .05)
        out["lawshe"] = {"experts": n, "items": [{"item": k, "cvr": (sum(map(bool, v)) - n / 2) / (n / 2), "beyond_chance": sum(map(bool, v)) >= need_} for k, v in ess.items()],
                         "essential_votes_needed": need_ if need_ <= n else None, "rule": "Votes needed so that agreement by chance has a probability of 5% or less (one-sided exact binomial)." + ("" if need_ <= n else f" With {n} experts even full agreement does not reach this.")}
    return clean({**out, "note": "Content validity is the judgement of these experts. Report who they were and how they were chosen. It says nothing about reliability or structure."})


def _answers(q, path, sheet=None):
    """Answers as numbers, with option texts translated to their codes and impossible values listed."""
    from .datasets import load_data

    pd = need("pandas")
    df, bad = load_data(path, sheet), []
    items = [i for i in q["items"] if i["type"] in ("likert", "number")]
    absent = [i["id"] for i in items if i["id"] not in df.columns]
    if absent:
        raise PhdriError("unknown_column", f"The answers have no column for: {absent}", "Name the columns after the item ids.")
    for i in items:
        s = df[i["id"]]
        core = [x for x in i.get("options", []) if not _DK.search(x)]
        if i["type"] == "likert":
            code = {x.strip().casefold(): n for n, x in enumerate(core, 1)}
            dk = {x.strip().casefold() for x in i["options"] if _DK.search(x)}
            s = s.map(lambda v: None if pd.isna(v) or str(v).strip().casefold() in dk else code.get(str(v).strip().casefold(), v))
        num = pd.to_numeric(s, errors="coerce")
        lo, hi = (1, len(core)) if i["type"] == "likert" else (i.get("minimum", -math.inf), i.get("maximum", math.inf))
        num = num.mask(num < 0) if i["type"] == "likert" else num
        wrong = (num < lo) | (num > hi) | (num.isna() & s.notna() & ~s.astype(str).str.match(r"^-\d+(\.0)?$")) | ((num % 1 != 0) & num.notna() if i["type"] == "likert" else False)
        if wrong.any():
            bad.append({"item": i["id"], "rows": [int(x) + 2 for x in df.index[wrong][:10]], "count": int(wrong.sum()), "allowed": f"{lo:g} to {hi:g}"})
        df[i["id"]] = num.mask(wrong)
    return df, bad


def score(q: dict, path, out=None, min_answered=.8, sheet=None) -> dict:
    """Turn answers into construct scores: reversed items are turned round and the mean is taken when enough items were answered."""
    from . import models

    validate(q, "questionnaire")
    if not 0 < min_answered <= 1:
        raise PhdriError("invalid_input", "min_answered is a share between 0 and 1.")
    np, pd = need("numpy"), need("pandas")
    cons, _, _ = _ids(q)
    df, bad = _answers(q, path, sheet)
    res, scores = {}, pd.DataFrame(index=df.index)
    lik = [i for i in q["items"] if i["type"] == "likert"]
    for c, d in cons.items():
        its = [i for i in lik if i.get("construct") == c]
        if not its:
            continue
        pts = {len([x for x in i["options"] if not _DK.search(x)]) for i in its}
        if len(pts) > 1:
            res[c] = {"name": d["name"], "scored": False, "why": "Its items have different numbers of points."}
            continue
        k = pts.pop()
        X = pd.DataFrame({i["id"]: (k + 1 - df[i["id"]]) if i.get("reverse") else df[i["id"]] for i in its})
        need_ = math.ceil(min_answered * len(its) - 1e-9)
        s = X.mean(axis=1).where(X.notna().sum(axis=1) >= need_)
        scores[c] = s
        r = {"name": d["name"], "scored": True, "items": [i["id"] for i in its], "reversed": [i["id"] for i in its if i.get("reverse")], "range": [1, k], "n": int(s.notna().sum()), "not_scored": int(s.isna().sum()), "mean": s.mean(), "sd": s.std(), "median": s.median()}
        if len(its) > 1:
            try:
                m = models.reliability(X, list(X.columns), boot=500)
                r |= {"alpha": m["statistic"]["alpha"], "alpha_ci95": m["ci"], "omega_total": m["statistic"]["omega_total"], "item_statistics": m["items"], "complete_cases": m["n"], "advice": m["advice"][:-3] + m["advice"][-1:]}
            except PhdriError as exc:
                r["reliability"] = exc.message
        res[c] = r
    if not res:
        raise PhdriError("invalid_input", "No construct has likert items, so there is nothing to score.")
    L = df[[i["id"] for i in lik]]
    same = L.index[(L.nunique(axis=1) == 1) & (L.notna().sum(axis=1) >= max(5, .8 * L.shape[1]))]
    r = {"respondents": len(df), "constructs": res, "impossible_answers": bad, "same_answer_throughout": [int(i) + 2 for i in same[:20]], "rule": f"Mean of the items, when at least {min_answered:.0%} of them were answered.",
         "note": "Impossible answers were left out. People who gave one answer throughout are listed, not removed: decide by a rule set in advance and report it. " + NOTE}
    if out:
        keep = df[["respondent"]] if "respondent" in df.columns else pd.DataFrame({"row": df.index + 2})
        skip = {i["id"] for i in q["items"] if i["type"] in ("likert", "open")} | {"respondent"}
        other = [c for c in df.columns if c not in skip and c not in scores.columns and c != "row"]
        r["kept_columns"] = other
        keep = pd.concat([keep, df[other]], axis=1)
        r["file"] = str(write_table(clean(pd.concat([keep, scores.round(4)], axis=1).to_dict("records")), out))
    return clean(r)


def pilot(q: dict, path, sheet=None) -> dict:
    """Item statistics from a pilot: answers left out, floor and ceiling, spread, and fit with the rest of the scale."""
    validate(q, "questionnaire")
    s = score(q, path, sheet=sheet)
    df, bad = _answers(q, path, sheet)
    fit = {r["item"]: r["item_rest_correlation"] for c in s["constructs"].values() for r in c.get("item_statistics", [])}
    rows, n = [], len(df)
    for i in q["items"]:
        if i["id"] not in df.columns:
            continue
        v, flags = df[i["id"]], []
        miss = float(v.isna().mean())
        r = {"item": i["id"], "missing": miss}
        if miss > .1 and not i.get("ask_if"):
            flags.append("more than 10% left it out")
        if i["type"] == "likert" and v.notna().any():
            k = len([x for x in i["options"] if not _DK.search(x)])
            r |= {"floor": float((v == 1).sum() / v.notna().sum()), "ceiling": float((v == k).sum() / v.notna().sum()), "sd": v.std()}
            if max(r["floor"], r["ceiling"]) > .5:
                flags.append("more than half chose one end")
            if i["id"] in fit:
                r["item_rest_correlation"] = fit[i["id"]]
                if fit[i["id"]] is not None and fit[i["id"]] < .3:
                    flags.append("fits poorly with the other items" + (" (is the direction right?)" if fit[i["id"]] < 0 else ""))
        rows.append({**r, "look_at": flags})
    return clean({"respondents": n, "items": rows, "to_revise": [r["item"] for r in rows if r["look_at"]], "impossible_answers": bad, "small_pilot": n < 30,
                  "note": "In a small pilot these figures are very uncertain. Use them to find questions to ask people about, not to drop items by number alone. Do not add pilot answers to the main data if questions change. " + ("With fewer than 30 people, reliability cannot be judged." if n < 30 else "")})


def sample(proportion=.5, margin=.05, confidence=.95, population=None, response=1.0, design_effect=1.0) -> dict:
    """People to invite for a survey estimate of a share, with finite population, clustering and non-response."""
    from statistics import NormalDist

    if not (0 < proportion < 1 and 0 < margin < 1 and 0 < confidence < 1 and 0 < response <= 1 and design_effect >= 1) or (population is not None and population < 1):
        raise PhdriError("invalid_input", "Shares lie between 0 and 1, the design effect is at least 1 and the population at least 1.")
    z = NormalDist().inv_cdf(.5 + confidence / 2)
    n0 = z * z * proportion * (1 - proportion) / margin ** 2
    n = n0 / (1 + (n0 - 1) / population) if population else n0
    n *= design_effect
    n = min(math.ceil(n - 1e-9), population) if population else math.ceil(n - 1e-9)
    inv = math.ceil(n / response - 1e-9)
    warn = [f"{inv} invitations are needed, but the population has {population}."] if population and inv > population else []
    return {"completed_answers": n, "to_invite": inv, "assumes": {"share": proportion, "margin": margin, "confidence": confidence, "population": population, "response_rate": response, "design_effect": design_effect}, "warnings": warn,
            "note": "This holds for random samples. A convenience sample has no margin of error, whatever its size. A low response rate can bias the result even when the number is reached. For comparing groups use: stats power."}
