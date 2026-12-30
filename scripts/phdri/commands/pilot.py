"""phd.py pilot: forms for real users, and the feedback report."""


def register(group, cmd, A):
    def m():
        from phdri import pilot

        return pilot

    from phdri.pilot import ROLES

    d = A("dir", help="folder of the pilot record")
    g = group("pilot", "Pilot with scholars and supervisors")
    cmd(g, "form", "Write an empty feedback form", lambda a: m().form(a.role, a.out), A("role", choices=list(ROLES)), A("--out", required=True))
    cmd(g, "collect", "Read filled forms into the record", lambda a: m().collect(a.dir, a.files), d, A("files", nargs="+"))
    cmd(g, "summary", "Show the results so far", lambda a: m().summary(a.dir), d)
    cmd(g, "issue", "Update a reported problem", lambda a: m().issue(a.dir, a.id, a.status, a.note, a.priority), d, A("id"), A("--status"), A("--note"), A("--priority"))
    cmd(g, "withdraw", "Delete one person's answers", lambda a: m().withdraw(a.dir, a.code), d, A("code"))
    cmd(g, "report", "Write the feedback report", lambda a: m().report(a.dir, a.out), d, A("--out", required=True))
