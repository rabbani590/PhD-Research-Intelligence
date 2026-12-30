"""phd.py quality: evaluate a research output on eight dimensions."""


def register(group, cmd, A):
    def m():
        from phdri import quality

        return quality

    def rate(a):
        from phdri.common import read_json

        return m().rate(a.dir, read_json(a.file))

    d = A("dir")
    g = group("quality", "Evaluate a research output")
    cmd(g, "start", "Run the program checks", lambda a: m().start(a.dir, a.file, a.refs, a.evidence, not a.not_empirical), d, A("file"), A("--refs"), A("--evidence", metavar="DIR"), A("--not-empirical", action="store_true", help="skip the usual parts of an empirical report"))
    cmd(g, "rate", "Add one reader's ratings", rate, d, A("file", help="schemas/quality-rating.schema.json"))
    cmd(g, "show", "Show the evaluation", lambda a: m().show(a.dir), d)
    cmd(g, "report", "Write the evaluation report", lambda a: m().report(a.dir, a.out), d, A("--out", required=True))
