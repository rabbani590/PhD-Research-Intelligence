"""phd.py gap: the research gap evidence engine."""


def register(group, cmd, A):
    def m():
        from phdri import gapengine

        return gapengine

    def data(a):
        from phdri.common import read_json

        return read_json(a.file)

    def read(p):
        from phdri.common import read_json

        return read_json(p)

    def analyse(a):
        r = m().analyse(data(a), a.today, a.dominant)
        if a.out:
            r["file"] = m().save(r, a.out)
        return r

    f = A("file")
    g = group("gap", "Research gap evidence engine")
    cmd(g, "extract", "Draft a coding sheet from a folder of papers", lambda a: m().extract(a.dir, a.out), A("dir"), A("--out"))
    cmd(g, "contradictions", "Find studies that disagree", lambda a: m().contradictions(data(a)), f)
    cmd(g, "analyse", "Propose gaps and grade the evidence for each", analyse, f, A("--out"), A("--today", metavar="YYYY-MM-DD"), A("--dominant", type=float, default=.7, help="share at which one value counts as dominant"))
    cmd(g, "compare", "Show how the grades changed between two results", lambda a: m().compare(data(a), read(a.newer)), f, A("newer"))
    cmd(g, "verify", "Check quoted passages against the papers", lambda a: m().verify(data(a), a.papers), f, A("--papers", required=True, metavar="DIR"))
    cmd(g, "report", "Write the gap report", lambda a: m().report(data(a), a.out), f, A("--out", required=True))
