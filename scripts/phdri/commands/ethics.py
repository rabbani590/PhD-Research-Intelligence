"""phd.py ethics: preparation for ethics review."""


def register(group, cmd, A):
    def m():
        from phdri import ethics

        return ethics

    def js(path):
        from phdri.common import read_json

        return read_json(path)

    g = group("ethics", "Prepare for ethics review and keep the approval on record")
    cmd(g, "check", "List what a study plan needs before review", lambda a: m().check(m().load(a.file)), A("file"))
    cmd(g, "draft", "Draft an application, information sheet, consent form, assent form or amendment", lambda a: m().draft(m().load(a.file), a.kind, a.out), A("file"), A("--kind", required=True, choices=["application", "information_sheet", "consent_form", "assent", "amendment"]), A("--out", required=True))
    cmd(g, "consent", "Check an information sheet or consent form", lambda a: m().consent_check(a.file), A("file"))
    cmd(g, "record", "Record a committee's decision with its letter", lambda a: m().record(a.dir, js(a.file), a.by), A("dir"), A("file"), A("--by", required=True, metavar="NAME"))
    cmd(g, "status", "Show whether a recorded approval covers the work today", lambda a: m().status(a.dir, a.today), A("dir"), A("--today", metavar="DATE"))
