"""phd.py review: systematic review records."""
from phdri.common import read_json


def register(group, cmd, A):
    from phdri import sysreview as m

    g = group("review", "Systematic review records")
    d, by = A("dir"), A("--by", required=True, metavar="NAME")
    stage = A("--stage", default="title_abstract", choices=list(m.STAGES))
    crit = A("--criterion", metavar="ID")
    dec = lambda **k: A("--decision", choices=list(m.DECISIONS), **k)
    rec = A("--record", required=True, metavar="ID")

    cmd(g, "init", "Start a review from a protocol", lambda a: m.init(a.dir, read_json(a.protocol)), d, A("--protocol", required=True))
    cmd(g, "status", "Show where the review stands", lambda a: m.status(a.dir), d)
    cmd(g, "amend", "Change a criterion as a logged deviation", lambda a: m.amend(a.dir, a.action, {k: v for k, v in (("id", a.id), ("kind", a.kind), ("text", a.text)) if v}, a.reason, a.by), d,
        A("--action", required=True, choices=["add", "change", "retire"]), A("--id", required=True), A("--kind", choices=["include", "exclude"]), A("--text"), A("--reason", required=True), by)
    cmd(g, "import", "Import records from one search", lambda a: m.import_records(a.dir, a.file, a.database, a.query, a.date, a.by, a.hits, a.limits, a.other_source), d, A("file"), A("--database", required=True),
        A("--query", required=True, help="the exact string that was run"), A("--date", required=True), A("--hits", type=int), A("--limits"), A("--other-source", action="store_true", help="found outside the databases"), by)
    cmd(g, "metadata", "Look up records that hold only a DOI", lambda a: m.fill_metadata(a.dir, a.by), d, by)
    cmd(g, "dedupe", "Remove certain duplicates, list possible ones", lambda a: m.dedupe(a.dir, a.by), d, by)
    cmd(g, "duplicate", "Decide a possible duplicate", lambda a: m.duplicate(a.dir, a.records[0], a.records[1], a.same, a.by), d, A("--records", nargs=2, required=True, metavar="ID"),
        A("--same", action="store_true", help="the same record; leave out to keep both"), by)
    cmd(g, "link", "Join several reports of one study", lambda a: m.link(a.dir, a.study, a.records, a.by), d, A("--study", required=True), A("--records", nargs="+", required=True, metavar="ID"), by)
    cmd(g, "queue", "List records a reviewer still has to judge", lambda a: m.queue(a.dir, a.reviewer, a.stage, a.limit, a.show_suggestions, a.out), d, A("--reviewer", required=True), stage,
        A("--limit", type=int, default=20), A("--show-suggestions", action="store_true"), A("--out", help="write a screening sheet (.csv)"))
    cmd(g, "screen", "Record a reviewer's decisions", lambda a: m.screen(a.dir, a.reviewer, a.stage, a.record, a.decision, a.criterion, a.note, a.sheet), d, A("--reviewer", required=True), stage, A("--record", metavar="ID"), dec(), crit, A("--note"), A("--sheet"))
    cmd(g, "suggest", "Store an AI suggestion, apart from decisions", lambda a: m.suggest(a.dir, a.stage, a.record, a.decision, a.criterion, a.quote, a.model, a.by), d, stage, rec, dec(required=True), crit, A("--quote"), A("--model", required=True), by)
    cmd(g, "conflicts", "List disagreements", lambda a: m.conflicts(a.dir, a.stage), d, A("--stage", choices=list(m.STAGES)))
    cmd(g, "resolve", "Settle a disagreement", lambda a: m.resolve(a.dir, a.record, a.stage, a.decision, a.reason, a.by, a.criterion), d, stage, rec, dec(required=True), crit, A("--reason", required=True), by)
    cmd(g, "agreement", "Agreement between reviewers", lambda a: m.agreement(a.dir, a.stage), d, stage)
    cmd(g, "fulltext", "Record whether a full text was obtained", lambda a: m.fulltext(a.dir, a.record, a.status, a.by, a.file, a.note), d, rec, A("--status", required=True, choices=["retrieved", "not_retrieved"]), A("--file"), A("--note"), by)
    cmd(g, "extract", "Record extracted data", lambda a: m.extract(a.dir, a.record, a.reviewer, read_json(a.data)), d, rec, A("--reviewer", required=True), A("--data", required=True, metavar="FILE"))
    cmd(g, "compare", "Compare double extraction", lambda a: m.compare_extraction(a.dir), d)
    cmd(g, "settle", "Settle an extracted value", lambda a: m.settle(a.dir, a.record, a.field, a.value, a.page, a.by, a.reason), d, rec, A("--field", required=True), A("--value", required=True), A("--page", required=True), A("--reason", required=True), by)
    cmd(g, "table", "Evidence table of included records", lambda a: m.evidence_table(a.dir, a.out), d, A("--out"))
    cmd(g, "prisma", "Flow counts from the record", lambda a: m.prisma(a.dir, a.spec), d, A("--spec", metavar="FILE", help="write a figure file for viz render"))
    cmd(g, "history", "Show the log", lambda a: m.history(a.dir, a.record), d, A("--record", metavar="ID"))
    cmd(g, "export", "Export records", lambda a: m.export(a.dir, a.out, a.set), d, A("--out", required=True), A("--set", default="included", choices=["all", "unique", "sought", "included", "excluded"]))
