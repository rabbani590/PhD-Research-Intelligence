"""Evidence rule shared by journals, conferences, impact, careers and ethics: a statement counts only with a place to check it and a date."""
from __future__ import annotations

import datetime as dt
import re

from .common import PhdriError

_LINK = re.compile(r"https?://[^\s/]+\.\S+|mailto:|email\b|doi:|10\.\d{4,9}/\S+", re.I)


def day(text, name: str) -> dt.date | None:
    """A date written YYYY-MM-DD, or None when it is empty."""
    if text in (None, ""):
        return None
    try:
        return text if isinstance(text, dt.date) else dt.date.fromisoformat(str(text))
    except ValueError as exc:
        raise PhdriError("invalid_input", f"'{name}' is not a real date: {text}", "Write dates as YYYY-MM-DD.") from exc


def today(text=None) -> dt.date:
    return day(text, "today") or dt.date.today()


def problem(item: dict, now: dt.date | None = None, max_age: int | None = None) -> str | None:
    """Why a statement cannot be relied on, or None. item: {"source": link or 'email', "checked_on": date}"""
    if not _LINK.match(str(item.get("source") or "")):
        return "no source link (use 'email' for a message received)"
    try:
        d = dt.date.fromisoformat(str(item.get("checked_on")))
    except ValueError:
        return "no valid checked_on date (YYYY-MM-DD)"
    now = now or dt.date.today()
    if d > now + dt.timedelta(days=1):
        return "checked_on is in the future"
    if max_age is not None and (now - d).days > max_age:
        return f"checked {(now - d).days} days ago; check it again"
    return None


def weigh(checks, table: dict) -> tuple[list, list, list, list]:
    """Sort dated answers into concerns, points in favour, open questions and rejected evidence. table: id -> (question, answer that is a concern, weight, where to check)."""
    checks = checks or {}
    if isinstance(checks, list):
        ids = [c.get("id") if isinstance(c, dict) else None for c in checks]
        if None in ids or len(set(ids)) < len(ids):
            raise PhdriError("invalid_input", "Each check needs its own 'id', used once.", "Use: " + ", ".join(table))
        checks = {c["id"]: c for c in checks}
    bad = set(checks) - set(table)
    if bad:
        raise PhdriError("invalid_input", f"Unknown check(s): {sorted(bad)}", "Use: " + ", ".join(table))
    concerns, favour, open_, rejected = [], [], [], []
    for k, (question, worry, weight, where) in table.items():
        c = checks.get(k) or {"answer": "unknown"}
        ans = c.get("answer")
        ans = {True: "yes", False: "no"}.get(ans, ans)
        if ans not in ("yes", "no", "unknown"):
            raise PhdriError("invalid_input", f"{k}: the answer must be yes, no or unknown.")
        if ans != "unknown":
            why = problem(c)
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
            item["note"] = (item.get("note", "") + " Not being listed is not a warning sign in itself; many sound ones are not.").strip()
            favour_neutral = item
            concerns.append({**favour_neutral, "weight": 0})
    return sorted(concerns, key=lambda c: -c["weight"]), favour, open_, rejected


def deadlines(items: list[dict], now=None, max_age=30) -> list[dict]:
    """Days left for each dated item, soonest first. An entry without a link and a recent check is marked and not trusted."""
    now, out = today(now), []
    for i in items:
        for name, d in (i.get("dates") or {}).items():
            when = day(d, name)
            if when:
                out.append({"name": i.get("name"), "what": name, "date": str(when), "days_left": (when - now).days, "state": "past" if when < now else "open", "warning": problem(i, now, max_age)})
    return sorted(out, key=lambda r: r["date"])
