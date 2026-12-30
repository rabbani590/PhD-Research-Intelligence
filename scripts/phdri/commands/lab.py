"""phd.py lab: laboratory notebook, protocols, equipment, samples and experiments."""
from __future__ import annotations


def register(group, cmd, A):
    def m():
        from phdri import lab

        return lab

    def data(text):
        from phd import js

        return js(text, "--data")

    g = group("lab", "Laboratory record")
    day = A("--today", metavar="YYYY-MM-DD", help="work out dates as on this day")
    cmd(g, "init", "Start a laboratory record", lambda a: m().init(a.dir, a.name, a.by), A("dir"), A("--name", required=True), A("--by", required=True))
    cmd(g, "record", "Add an entry, protocol, sample, booking or other event", lambda a: m().record(a.dir, a.by, a.type, data(a.data), a.today), A("dir"), A("--by", required=True), A("--type", required=True), A("--data", required=True), day)
    cmd(g, "show", "Show the record, or one item", lambda a: m().show(a.dir, a.group_name, a.id), A("dir"), A("--group", dest="group_name", choices=["entries", "protocols", "equipment", "samples", "experiments", "bookings", "deviations"]), A("--id"))
    cmd(g, "status", "Show what needs attention", lambda a: m().status(a.dir, a.today), A("dir"), day)
    cmd(g, "verify", "Check that the record was not altered", lambda a: m().verify(a.dir, a.head), A("dir"), A("--head", help="a head hash noted earlier"))
    cmd(g, "report", "Write one experiment as a document", lambda a: m().report(a.dir, a.experiment, a.out, a.today), A("dir"), A("--experiment", required=True), A("--out", required=True), day)
