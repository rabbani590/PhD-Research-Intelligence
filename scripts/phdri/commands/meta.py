"""phd.py meta: meta-analysis."""


def register(group, cmd, A):
    def m():
        from phdri import meta

        return meta

    def run(a):
        return m().analyse(a.file, measure=a.measure, model=a.model, method=a.method, hartung_knapp=a.hartung_knapp, subgroup=a.subgroup, moderators=a.moderator or [], alpha=a.alpha, out=a.out, allow_dependent=a.allow_dependent)

    def verify(a):
        from integrations.rbridge import run_code

        return run_code(m().r_code(a.measure, "PHDRI_DATA", a.method, a.model, a.hartung_knapp), a.file)

    def fig(a):
        from phdri.common import read_json

        return m().figures(read_json(a.file), a.out)

    import argparse

    core = [A("--measure", required=True, choices=["SMD", "MD", "OR", "RR", "RD", "COR", "PLO", "GEN"]), A("--model", default="random", choices=["random", "fixed"]), A("--method", default="REML", choices=["REML", "DL", "PM"]),
            A("--hartung-knapp", action=argparse.BooleanOptionalAction, default=True)]
    g = group("meta", "Meta-analysis")
    cmd(g, "measures", "List effect measures and the columns they need", lambda a: m().MEASURES)
    cmd(g, "run", "Pool studies from a CSV or XLSX file", run, A("file"), *core, A("--subgroup"), A("--moderator", action="append"), A("--alpha", type=float, default=.05), A("--allow-dependent", action="store_true", help="accept several effects per study; the interval will be too narrow"), A("--out"))
    cmd(g, "figures", "Draw the forest and funnel plots", fig, A("file"), A("--out", required=True, metavar="DIR"))
    cmd(g, "code", "Write the same analysis for R (metafor)", lambda a: {"r": m().r_code(a.measure, a.data, a.method, a.model, a.hartung_knapp)}, *core, A("--data", default="studies.csv"))
    cmd(g, "verify-r", "Run the same analysis in R, if metafor is installed", verify, A("file"), *core)
