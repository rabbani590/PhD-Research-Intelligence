"""phd.py grant: funding calls, eligibility, budgets and proposal checks."""
from __future__ import annotations


def _g():
    from phdri import grants

    return grants


def _budget(a):
    from phdri.common import write_table

    g = _g()
    r = g.budget(g.load(a.file))
    if a.out:
        r["file"] = str(write_table(g.budget_table(r), a.out))
    return r


def _show(a):
    from integrations.funding import opportunity

    r = opportunity(a.id)
    return {**r, "check": _g().freshness(r), "note": _g().CONFIRM}


def register(group, cmd, A):
    g = group("grant", "Funding calls and applications")
    cmd(g, "search", "Search open calls, or awards already made", lambda a: _g().search(a.query, a.source, a.limit, a.include_closed), A("query"),
        A("--source", default="grants_gov", choices=["grants_gov", "nih_reporter", "openalex"]), A("--limit", type=int, default=20), A("--include-closed", action="store_true"))
    cmd(g, "show", "Show one Grants.gov call", _show, A("id"))
    cmd(g, "eligibility", "Check recorded eligibility criteria", lambda a: _g().eligibility(_g().load(a.file)), A("file"))
    cmd(g, "budget", "Add up a budget and compare it with the limits", _budget, A("file"), A("--out", help="also write a .xlsx, .csv or .md table"))
    cmd(g, "requirements", "List what is still to do", lambda a: _g().requirements(_g().load(a.file), a.today), A("file"), A("--today", metavar="YYYY-MM-DD"))
    cmd(g, "check", "Compare a draft with the required sections", lambda a: _g().check_proposal(a.draft, _g().load(a.grant)), A("draft"), A("--grant", required=True, metavar="FILE"))
