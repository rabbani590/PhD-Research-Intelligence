"""phd.py secure and dashboard."""


def register(group, cmd, A):
    def s():
        from phdri import secure

        return secure

    def dash(a, write):
        from phdri import dashboard

        if write and a.role == "student" and not a.no_history:
            dashboard.keep(a.dir, a.review, a.today)
        d = dashboard.collect(a.dir, a.role, a.review, a.today)
        return dashboard.write(d, a.out) if write else d

    g = group("secure", "Encrypt research files with a passphrase")
    cmd(g, "encrypt", "Encrypt a file", lambda a: s().encrypt(a.file, a.out), A("file"), A("--out"))
    cmd(g, "decrypt", "Decrypt a file", lambda a: s().decrypt(a.file, a.out), A("file"), A("--out", required=True))
    cmd(g, "lock", "Encrypt a project record and remove the readable copy", lambda a: s().lock(a.dir), A("dir"))
    cmd(g, "unlock", "Restore a locked project record", lambda a: s().unlock(a.dir), A("dir"))

    role = A("--role", required=True, choices=["student", "supervisor"])
    common = [A("dir"), role, A("--review", metavar="DIR", help="folder of a systematic review record"), A("--today", metavar="YYYY-MM-DD")]
    g = group("dashboard", "Project dashboard from recorded facts")
    cmd(g, "data", "Show the dashboard as JSON", lambda a: dash(a, False), *common)
    cmd(g, "build", "Write the dashboard as one HTML page", lambda a: dash(a, True), *common, A("--out", required=True), A("--no-history", action="store_true", help="do not keep today's counts in the project record"))
