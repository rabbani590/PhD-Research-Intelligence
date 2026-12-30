"""phd.py supervision: Supervisor Review Mode."""


def register(group, cmd, A):
    def m():
        from phdri import supervision

        return supervision

    def add(a):
        from phdri.common import read_json

        return m().add(a.dir, read_json(a.file))

    d, by = A("dir"), A("--by", required=True, metavar="NAME", help="the supervisor")
    more = [A("--refs", help="reference list, .bib or .json"), A("--evidence", metavar="DIR", help="folder of an evidence record")]
    g = group("supervision", "Review a thesis or paper for its supervisor")
    cmd(g, "start", "Read the text and prepare the review", lambda a: m().start(a.dir, a.files, a.title, a.scholar, a.refs, a.evidence), d, A("files", nargs="+"), A("--title"), A("--scholar"), *more)
    cmd(g, "add", "Save a reading of the text", add, d, A("file", help="schemas/supervision.schema.json"))
    cmd(g, "decide", "Record the supervisor's decision on one point", lambda a: m().decide(a.dir, a.id, a.outcome, a.by, a.note, a.severity), d, A("--id", required=True), A("--outcome", required=True, choices=["confirmed", "dropped", "solved"]), by, A("--note"), A("--severity", choices=["critical", "major", "moderate", "minor"]))
    cmd(g, "revise", "Read a changed text as a new round", lambda a: m().revise(a.dir, a.files, a.refs, a.evidence), d, A("files", nargs="+"), *more)
    cmd(g, "conclude", "Record the supervisor's own overall judgement", lambda a: m().conclude(a.dir, a.by, a.text), d, by, A("--text", required=True))
    cmd(g, "status", "Show open points and what was not read", lambda a: m().status(a.dir), d)
    cmd(g, "report", "Write the ten-part review", lambda a: m().report(a.dir, a.out), d, A("--out", required=True))
