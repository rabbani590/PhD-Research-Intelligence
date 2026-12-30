"""phd.py rdm: research data management."""


def register(group, cmd, A):
    def m():
        from phdri import rdm

        return rdm

    def js(path):
        from phdri.common import read_json

        return read_json(path)

    def listed(t):
        return [x.strip() for x in t.split(",") if x.strip()]

    def release(a):
        from pathlib import Path

        return m().release(m().load_record(a.file), a.project, Path(a.file).parent, a.today)

    f, sheet = A("file"), A("--sheet", help="sheet of a workbook, or table of a database")
    g = group("rdm", "Manage research data")
    cmd(g, "dictionary", "Draft a data dictionary", lambda a: m().dictionary(a.file, a.out, a.sheet), f, A("--out"), sheet)
    cmd(g, "quality", "Check data against the dictionary", lambda a: m().quality(a.file, a.rules, a.sheet, a.today), f, A("--rules", metavar="DICTIONARY"), sheet, A("--today", metavar="DATE"))
    cmd(g, "risk", "Measure the risk that a person can be recognised", lambda a: m().risk(a.file, listed(a.known), a.sensitive, a.k, a.sheet), f, A("--known", required=True, metavar="COLUMNS", help="traits that others could know, separated by commas"), A("--sensitive"), A("--k", type=int, default=5), sheet)
    cmd(g, "deidentify", "Write a copy with fewer identifying details", lambda a: m().deidentify(a.file, js(a.steps), a.out, a.key, a.sheet), f, A("--steps", required=True), A("--out", required=True), A("--key", metavar="FILE", help="key for codes; keep it apart from the copy"), sheet)
    cmd(g, "metadata", "Check a dataset record and write its README", lambda a: m().metadata(m().load_record(a.file), a.out), f, A("--out"))
    cmd(g, "fair", "Go through the FAIR principles", lambda a: m().fair(m().load_record(a.file)), f)
    cmd(g, "plan", "Write a data management plan", lambda a: m().plan(js(a.file), a.out), f, A("--out", required=True))
    cmd(g, "release", "Decide whether a dataset may be shared", release, f, A("--project"), A("--today", metavar="DATE"))
