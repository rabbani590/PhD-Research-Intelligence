"""phd.py defence: Research Defence Mode."""


def register(group, cmd, A):
    def m():
        from phdri import defence

        return defence

    def data(a):
        from phdri.common import read_json

        return read_json(a.file)

    d, i, by = A("dir"), A("--id", required=True), A("--by", required=True, metavar="NAME")
    g = group("defence", "Challenge a manuscript before submission")
    cmd(g, "start", "Read the manuscript and prepare it for the four reviewers", lambda a: m().start(a.dir, a.files, a.title), d, A("files", nargs="+"), A("--title"))
    cmd(g, "add", "Save one reviewer's findings", lambda a: m().add(a.dir, data(a)), d, A("file"))
    cmd(g, "answer", "Record the author's answer", lambda a: m().answer(a.dir, a.id, a.how, a.text, a.by), d, i, A("--how", required=True, choices=["defend", "revise", "accept_limit"]), A("--text", required=True), by)
    cmd(g, "judge", "Record whether the answer resolves the challenge", lambda a: m().judge(a.dir, a.id, a.outcome, a.reason, a.by), d, i, A("--outcome", required=True, choices=["resolved", "stands"]), A("--reason", required=True), by)
    cmd(g, "revise", "Read a changed manuscript as a new round", lambda a: m().revise(a.dir, a.files), d, A("files", nargs="+"))
    cmd(g, "status", "Show what is open", lambda a: m().status(a.dir), d)
    cmd(g, "report", "Write the defence report", lambda a: m().report(a.dir, a.out), d, A("--out", required=True))
