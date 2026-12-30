"""One polite HTTP client for every scholarly service.

Only search terms and identifiers leave the computer. Keys are sent in headers where the service allows it,
and are removed from every error message.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import threading
import time
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit

from phdri import __version__
from phdri.common import PhdriError, need

USER_AGENT = f"phd-research-intelligence/{__version__}"
TIMEOUT = (5, 20)
MAX_WAIT = 20.0      # longest single wait accepted from a Retry-After header
MAX_BYTES = 20 * 1024 ** 2
CACHE_SECONDS = 7 * 24 * 3600
SECRET_PARAMS = {"api_key", "key", "mailto", "email"}

# Smallest gap in seconds between requests to each host. Chosen below the published limits.
INTERVAL = {
    "api.crossref.org": 0.25, "api.openalex.org": 0.15, "eutils.ncbi.nlm.nih.gov": 0.4,
    "api.semanticscholar.org": 1.1, "api.zotero.org": 0.3, "api.uspto.gov": 1.1, "doi.org": 0.3, "localhost": 0.0,
}
_last: dict[str, float] = {}
_lock = threading.Lock()
_session = None


def offline() -> bool:
    return os.environ.get("PHDRI_OFFLINE", "").strip().lower() in ("1", "true", "yes", "on")


def contact_email() -> str | None:
    """Only the address the user chose to share, never one found elsewhere."""
    e = os.environ.get("PHDRI_CONTACT_EMAIL", "").strip()
    return e if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", e) else None


def env(name: str) -> str | None:
    v = os.environ.get(name, "").strip()
    return v if v and not v.startswith("${") else None  # an unexpanded ${NAME} counts as unset


def session():
    global _session
    if _session is None:
        _session = need("requests").Session()
        _session.headers["User-Agent"] = USER_AGENT
    return _session


def _wait_turn(host: str) -> None:
    gap = INTERVAL.get(host, 0.5)
    with _lock:
        now = time.monotonic()
        start = max(now, _last.get(host, -1e9) + gap)
        _last[host] = start
    if start > now:
        time.sleep(start - now)


def _retry_after(resp) -> float | None:
    v = resp.headers.get("Retry-After") or resp.headers.get("Backoff")
    if not v:
        return None
    try:
        return max(0.0, float(v))
    except ValueError:
        try:
            return max(0.0, parsedate_to_datetime(v).timestamp() - time.time())
        except (TypeError, ValueError):
            return None


def _cache_file(url: str, params: dict, accept: str) -> Path | None:
    d = env("PHDRI_CACHE_DIR")
    if not d:
        return None
    public = sorted((k, str(v)) for k, v in params.items() if k not in SECRET_PARAMS)
    return Path(d).expanduser() / (hashlib.sha256(json.dumps([url, public, accept]).encode()).hexdigest() + ".json")


def get(url: str, params: dict | None = None, headers: dict | None = None, service: str = "service", accept: str = "application/json",
        retries: int = 3, cache: bool = True) -> str:
    """GET a URL and return its text, or raise a PhdriError that says what kind of failure it was."""
    params = {k: v for k, v in (params or {}).items() if v is not None}
    host = urlsplit(url).hostname or ""
    local = host in ("localhost", "127.0.0.1")
    cached = _cache_file(url, params, accept) if cache and not local else None
    if cached and cached.exists() and time.time() - cached.stat().st_mtime < CACHE_SECONDS:
        try:
            return json.loads(cached.read_text(encoding="utf-8"))["body"]
        except (ValueError, KeyError, OSError):
            pass
    if offline() and not local:
        raise PhdriError("offline", f"{service} was not contacted because PHDRI_OFFLINE is set.", "Unset PHDRI_OFFLINE to allow lookups.")
    requests = need("requests")
    problem = None
    for attempt in range(retries + 1):
        _wait_turn(host)
        try:
            r = session().get(url, params=params, headers={"Accept": accept, **(headers or {})}, timeout=TIMEOUT, allow_redirects=host == "doi.org")
        except requests.exceptions.RequestException as exc:
            # The exception text can hold the full URL with a key, so only its type is reported.
            problem = PhdriError("network_error", f"{service} could not be reached ({type(exc).__name__}).",
                                 "Check the internet connection or proxy. The item stays unverified; it has not been shown to be missing.")
            delay = 2 ** attempt * 0.5
        else:
            code = r.status_code
            if code == 200:
                if len(r.content) > MAX_BYTES:
                    raise PhdriError("service_error", f"{service} sent an unexpectedly large reply.")
                if "charset" not in r.headers.get("Content-Type", "").lower():
                    r.encoding = "utf-8"
                if cached:
                    try:
                        cached.parent.mkdir(parents=True, exist_ok=True)
                        cached.write_text(json.dumps({"body": r.text}), encoding="utf-8")
                    except OSError:
                        pass
                return r.text
            if code in (401, 403):
                raise PhdriError("auth_failed", f"{service} refused access (HTTP {code}).", "Check the API key, or remove it to use public access where the service allows it.")
            if code in (404, 410):
                raise PhdriError("not_found", f"{service} has no such record.")
            if code == 429:
                problem = PhdriError("rate_limited", f"{service} is limiting requests.", "Wait and try again, or set the service's API key.")
            elif code >= 500:
                problem = PhdriError("service_error", f"{service} is having trouble (HTTP {code}).", "Try again later.")
            else:
                raise PhdriError("service_error", f"{service} rejected the request (HTTP {code}).", "Check the search terms or identifier.")
            asked = _retry_after(r)
            if asked is not None and asked > MAX_WAIT:
                problem.hint = f"The service asked for a wait of {asked:.0f} seconds. " + problem.hint
                break
            delay = asked if asked is not None else 2 ** attempt
        if attempt < retries:
            time.sleep(delay + random.uniform(0, 0.25))
    raise problem


def get_json(url: str, params: dict | None = None, headers: dict | None = None, service: str = "service", **kw):
    body = get(url, params, headers, service, **kw)
    try:
        return json.loads(body)
    except json.JSONDecodeError as exc:
        raise PhdriError("service_error", f"{service} sent a reply that is not valid JSON.", "Try again later.") from exc


def year_of(value) -> int | None:
    m = re.search(r"\b(1[5-9]\d\d|20\d\d)\b", str(value or ""))
    return int(m[1]) if m else None


def plain(text: str | None) -> str | None:
    """Remove markup such as <jats:p> or <i> from titles and abstracts."""
    if not text:
        return None
    import html

    return re.sub(r"\s+", " ", html.unescape(re.sub(r"</?[A-Za-z][^>]{0,200}>", " ", text))).strip() or None


def paper(source: str, **kw) -> dict:
    """The common shape for a search result."""
    base = {"id": None, "type": "article", "title": None, "authors": [], "year": None, "container": None, "volume": None, "issue": None, "pages": None,
            "publisher": None, "doi": None, "url": None, "abstract": None, "cited_by": None, "open_access_url": None, "retracted": None, "notices": None, "source": source}
    unknown = set(kw) - set(base)
    if unknown:
        raise ValueError(f"unknown fields: {unknown}")
    return base | kw
