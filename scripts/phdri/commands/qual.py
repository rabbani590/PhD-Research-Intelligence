"""phd.py qual: qualitative analysis records."""
from phdri.common import read_json


def register(group, cmd, A):
    from phdri import qualitative as m

    g = group("qual", "Qualitative analysis records")
    d, by = A("dir"), A("--by", required=True, metavar="NAME")
    place = (A("--document", required=True, metavar="ID"), A("--segment", type=int, required=True), A("--quote", required=True, help="the exact words"), by, A("--memo"),
             A("--origin", default="human", choices=["human", "ai_suggested"]), A("--model", help="the system behind an AI suggestion"))

    cmd(g, "init", "Start a project", lambda a: m.init(a.dir, a.title, a.approach), d, A("--title", required=True), A("--approach", help="for example 'reflexive thematic analysis'"))
    cmd(g, "status", "Show the state of the analysis", lambda a: m.status(a.dir), d)
    cmd(g, "pseudonymise", "Replace names with a map you supply", lambda a: m.pseudonymise(a.file, read_json(a.map), a.out), A("file"), A("--map", required=True, metavar="FILE"), A("--out", required=True))
    cmd(g, "import", "Import transcripts", lambda a: m.import_transcripts(a.dir, a.files, a.by, a.kind), d, A("files", nargs="+"), A("--kind", choices=["interview", "focus_group", "text"]), by)
    cmd(g, "show", "Show numbered segments", lambda a: m.show(a.dir, a.document, a.first, a.last), d, A("--document", required=True, metavar="ID"), A("--first", type=int, default=1), A("--last", type=int))
    cmd(g, "define", "Add or change a code", lambda a: m.codebook_set(a.dir, read_json(a.file), a.by, a.reason), d, A("--file", required=True, help="JSON with name, definition, include, exclude, example, parent"), A("--reason"), by)
    cmd(g, "merge", "Merge one code into another", lambda a: m.merge_codes(a.dir, a.source, a.target, a.by, a.reason), d, A("--source", required=True), A("--target", required=True), A("--reason", required=True), by)
    cmd(g, "codebook", "Show or export the codebook", lambda a: m.codebook(a.dir, a.out), d, A("--out"))
    cmd(g, "code", "Code a passage by its exact words", lambda a: m.code(a.dir, a.code, a.document, a.segment, a.quote, a.by, a.memo, a.origin, a.model), d, A("--code", required=True), *place)
    cmd(g, "narrative", "Mark a narrative element", lambda a: m.narrative(a.dir, a.element, a.document, a.segment, a.quote, a.by, a.memo, a.origin, a.model), d, A("--element", required=True, choices=list(m.ELEMENTS)), *place)
    cmd(g, "review", "Accept or reject a suggestion", lambda a: m.review(a.dir, a.coding, a.decision, a.by, a.memo), d, A("--coding", required=True, metavar="ID"), A("--decision", required=True, choices=["accept", "reject"]), A("--memo"), by)
    cmd(g, "memo", "Write a memo", lambda a: m.memo(a.dir, a.text, a.by, a.about), d, A("--text", required=True), A("--about"), by)
    cmd(g, "relate", "Axial coding: relate two codes", lambda a: m.relate(a.dir, a.source, a.relation, a.target, a.by, a.memo), d, A("--source", required=True), A("--relation", required=True, choices=list(m.RELATIONS)), A("--target", required=True), A("--memo", required=True), by)
    cmd(g, "core", "Selective coding: name the core category", lambda a: m.core(a.dir, a.code, a.by, a.memo), d, A("--code", required=True), A("--memo", required=True), by)
    cmd(g, "theme", "Add or change a theme", lambda a: m.theme(a.dir, read_json(a.file), a.by), d, A("--file", required=True, help="JSON with name, claim, support, contrary, contrary_note"), by)
    cmd(g, "trace", "Trace themes to codes, quotations and files", lambda a: m.trace(a.dir, a.out), d, A("--out", metavar="FILE", help="write a report as .md or .docx"))
    cmd(g, "content", "Content analysis counts", lambda a: m.content(a.dir, read_json(a.dictionary) if a.dictionary else None, a.unit, a.leave_out), d, A("--dictionary", metavar="FILE"), A("--unit", default="document", choices=["document", "speaker"]), A("--leave-out", action="append", metavar="SPEAKER"))
    cmd(g, "stories", "Show coded narratives in order", lambda a: m.narrative_map(a.dir, a.document), d, A("--document", metavar="ID"))
    cmd(g, "saturation", "New codes per transcript", lambda a: m.saturation(a.dir), d)
    cmd(g, "agreement", "Agreement between two coders", lambda a: m.agreement(a.dir, *a.coders), d, A("--coders", nargs=2, required=True, metavar="NAME"))
    cmd(g, "alpha", "Krippendorff's alpha for a table of nominal codes", lambda a: m.krippendorff_nominal(read_json(a.file)), A("file", help='JSON: {"ratings": [[coder 1], [coder 2]]}'))
    cmd(g, "verify-quotes", "Check a manuscript's quotations against the transcripts", lambda a: m.verify_quotes(a.dir, a.manuscript, a.min_words), d, A("manuscript"), A("--min-words", type=int, default=4))
    cmd(g, "export", "Export coded quotations", lambda a: m.export_quotes(a.dir, a.out, a.code), d, A("--out", required=True), A("--code"))
