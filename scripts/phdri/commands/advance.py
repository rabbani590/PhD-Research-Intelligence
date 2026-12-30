"""phd.py career, impact, conference."""


def register(group, cmd, A):
    def js(path):
        from phdri.common import read_json

        return read_json(path)

    def text(path):
        from phdri.documents import full_text, load

        return full_text(load(path))

    def m(name):
        import importlib

        return importlib.import_module(f"phdri.{name}")

    f, out, now = A("file"), A("--out", required=True), A("--today", metavar="DATE")
    job = A("--post", metavar="FILE", help="JSON: title, source, checked_on, deadline, criteria")
    g = group("career", "Academic record, CV and applications")
    cmd(g, "check", "Look for gaps, contradictions and missing evidence", lambda a: m("career").check(js(a.file), a.online, a.today), f, A("--online", action="store_true", help="look DOIs up"), now)
    cmd(g, "start", "First record from reference files and project memory", lambda a: m("career").start({k: v for k, v in (("family", a.family), ("given", a.given), ("orcid", a.orcid)) if v}, a.out, a.refs, a.project), A("--family", required=True), A("--given"), A("--orcid"), A("--refs", nargs="*", metavar="FILE", help="your papers as .bib or .json"), A("--project", metavar="DIR"), out)
    cmd(g, "cv", "Write a CV from the record", lambda a: m("career").cv(js(a.file), a.out, a.kind, a.style, a.narrative), f, A("--kind", default="postdoc", choices=["faculty", "postdoc", "fellowship", "teaching", "industry"]), A("--style", default="apa"), A("--narrative", action="store_true"), out)
    cmd(g, "support", "Compare a letter or statement with the record", lambda a: m("career").support(text(a.statement), js(a.file)), f, A("--statement", required=True, metavar="FILE"))
    cmd(g, "match", "Criteria of a post beside the record", lambda a: m("career").match(js(a.file), js(a.post), a.today), f, A("--post", required=True, metavar="FILE"), now)
    cmd(g, "interview", "Prepare for an interview", lambda a: m("career").interview(js(a.file), a.out, a.kind, js(a.post) if a.post else None), f, A("--kind", default="postdoc", choices=["faculty", "postdoc", "fellowship", "teaching", "industry"]), job, out)

    g = group("impact", "Research impact with evidence")
    cmd(g, "matrix", "What the evidence shows for each effect", lambda a: m("impact").matrix(js(a.file), a.today), f, now)
    cmd(g, "report", "Draft a report or case study", lambda a: m("impact").report(js(a.file), a.out, a.kind, a.today), f, A("--kind", default="impact", choices=["impact", "academic", "societal", "industry", "policy", "case-study"]), out, now)
    cmd(g, "plan", "What evidence to collect next", lambda a: m("impact").plan(js(a.file), a.out, a.today), f, out, now)

    cmd(g, "indicators", "Citation indicators from an export of your papers", lambda a: m("impact").indicators(m("biblio").load(a.files), a.database, a.source, a.exported_on, a.field, a.today), A("files", nargs="+"), A("--database", required=True), A("--source", required=True, metavar="URL"), A("--exported-on", required=True, metavar="DATE"), A("--field"), now)

    def conf(a):
        d = js(a.file)
        c = next((c for c in d.get("conferences") or [] if a.name in (None, c.get("name"))), None)
        if not c:
            from phdri.common import PhdriError

            raise PhdriError("not_found", "There is no such conference in the file.")
        return m("conference").assess(c)

    def partners(a):
        b = m("biblio")
        return m("conference").partners(b.load(a.files), b.load([a.mine]) if a.mine else None, a.me, a.top, a.today)

    g = group("conference", "Conferences and partners")
    cmd(g, "assess", "Weigh recorded evidence about a conference", conf, f, A("--name"))
    cmd(g, "shortlist", "Open calls, fit and evidence", lambda a: m("conference").shortlist(js(a.file), text(a.abstract) if a.abstract else None, a.today, a.out), f, A("--abstract", metavar="FILE"), now, A("--out"))
    cmd(g, "checklist", "Steps and dates for one submission", lambda a: m("conference").checklist(js(a.file), a.name, a.out, a.today), f, A("--name", required=True), out, now)
    cmd(g, "partners", "People who work on the topic, from exported records", partners, A("files", nargs="+"), A("--mine", metavar="FILE", help="records of your own papers"), A("--me", action="append", metavar="NAME", help='"Family, Given"'), A("--top", type=int, default=25), now)
    cmd(g, "proposal", "Draft a partnership proposal", lambda a: m("conference").proposal(js(a.file), a.out), f, out)
