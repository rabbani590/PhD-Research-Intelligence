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
