"""phd.py peer: rehearsal of journal peer review. The record is shared with Defence Mode."""


def register(group, cmd, A):
    def m(name="peer"):
        import importlib

        return importlib.import_module(f"phdri.{name}")

    def data(a):
        from phdri.common import read_json

        return read_json(a.file)

    d, i, by = A("dir"), A("--id", required=True), A("--by", required=True, metavar="NAME")
    g = group("peer", "Rehearse peer review before submission")
    cmd(g, "start", "Read the manuscript and prepare it for the four reviewers", lambda a: m().start(a.dir, a.files, a.title, a.refs), d, A("files", nargs="+"), A("--title"), A("--refs", help="reference list, .bib or .json"))
    cmd(g, "add", "Save one reviewer's report", lambda a: m("defence").add(a.dir, data(a)), d, A("file"))
    cmd(g, "answer", "Record the author's answer to a point", lambda a: m("defence").answer(a.dir, a.id, a.how, a.text, a.by), d, i, A("--how", required=True, choices=["defend", "revise", "accept_limit"]), A("--text", required=True), by)
    cmd(g, "judge", "Record whether the answer settles the point", lambda a: m("defence").judge(a.dir, a.id, a.outcome, a.reason, a.by), d, i, A("--outcome", required=True, choices=["resolved", "stands"]), A("--reason", required=True), by)
    cmd(g, "revise", "Read a changed manuscript as a new round", lambda a: m("defence").revise(a.dir, a.files), d, A("files", nargs="+"))
    cmd(g, "status", "Show what is open", lambda a: m("defence").status(a.dir), d)
    cmd(g, "assess", "Readiness by a fixed rule", lambda a: m().assess(a.dir), d)
    cmd(g, "report", "Write the reviewer reports, editorial summary and checklists", lambda a: m().report(a.dir, a.out), d, A("--out", required=True))
