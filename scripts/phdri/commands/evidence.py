"""phd.py evidence: claims, their sources, who confirmed them, and what changed."""


def register(group, cmd, A):
    def m():
        from phdri import evidence

        return evidence

    def data(v):
        import json

        from phdri.common import PhdriError, read_json

        if not v.lstrip().startswith("{"):
            return read_json(v[1:] if v.startswith("@") else v)
        try:
            return json.loads(v)
        except json.JSONDecodeError as exc:
            raise PhdriError("bad_json", f"The data are not valid JSON: {exc}", "On Windows, put them in a file and give its name.") from exc

    d, i, by = A("dir"), A("--id", required=True), A("--by", required=True, metavar="NAME", help="the person, never an AI")
    g = group("evidence", "Trace claims to their sources")
    cmd(g, "start", "Start an evidence record", lambda a: m().start(a.dir, a.title, a.ledger), d, A("--title", required=True), A("--ledger", metavar="FILE", help="begin with the claims of a claim ledger"))
    cmd(g, "add", "Add sources and claims", lambda a: m().add(a.dir, data(a.file)), d, A("file", help="schemas/evidence-input.schema.json"))
    cmd(g, "check", "Look up every quotation, and DOIs with --online", lambda a: m().check(a.dir, a.online), d, A("--online", action="store_true", help="send the DOIs to Crossref and DataCite"))
    cmd(g, "judge", "Record a person's reading of the source", lambda a: m().judge(a.dir, a.id, a.outcome, a.by, a.reason), d, i, A("--outcome", required=True, choices=["supports", "partly", "does_not_support", "contradiction_answered"]), A("--reason", required=True), by)
    cmd(g, "revise", "Change a claim and keep the old version", lambda a: m().revise(a.dir, a.id, data(a.data), a.why, a.by), d, i, A("--data", required=True), A("--why", required=True), by)
    cmd(g, "status", "Show where every claim stands", lambda a: m().status(a.dir), d)
    cmd(g, "trace", "Follow one claim to its passages and history", lambda a: m().trace(a.dir, a.id), d, i)
    cmd(g, "coverage", "Find sentences of a draft without support", lambda a: m().coverage(a.dir, a.files), d, A("files", nargs="+"))
    cmd(g, "ledger", "Write a claim ledger for report build", lambda a: m().ledger(a.dir, a.out), d, A("--out", required=True))
    cmd(g, "report", "Write the evidence report", lambda a: m().report(a.dir, a.out), d, A("--out", required=True))
