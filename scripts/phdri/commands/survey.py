"""phd.py survey: questionnaires."""


def register(group, cmd, A):
    def m():
        from phdri import survey

        return survey

    def js(path):
        from phdri.common import read_json

        return read_json(path)

    f, d, sheet, out = A("file"), A("--data", required=True), A("--sheet"), A("--out")
    g = group("survey", "Design and test questionnaires")
    cmd(g, "check", "Check wording, options, order and purpose", lambda a: m().check(m().load(a.file)), f)
    cmd(g, "codebook", "Write the codebook and an empty table for answers", lambda a: m().codebook(m().load(a.file), a.out, a.collect), f, out, A("--collect", metavar="FILE"))
    cmd(g, "form", "Write the questionnaire as a document", lambda a: m().form(m().load(a.file), a.out), f, A("--out", required=True))
    cmd(g, "validity", "Content validity from expert ratings", lambda a: m().content_validity(js(a.file)), f)
    cmd(g, "pilot", "Analyse a pilot", lambda a: m().pilot(m().load(a.file), a.data, a.sheet), f, d, sheet)
    cmd(g, "score", "Score the constructs", lambda a: m().score(m().load(a.file), a.data, a.out, a.min_answered, a.sheet), f, d, out, A("--min-answered", type=float, default=.8), sheet)
    cmd(g, "sample", "How many people to invite", lambda a: m().sample(a.proportion, a.margin, a.confidence, a.population, a.response, a.design_effect),
        A("--proportion", type=float, default=.5), A("--margin", type=float, default=.05), A("--confidence", type=float, default=.95), A("--population", type=int), A("--response", type=float, default=1.0), A("--design-effect", type=float, default=1.0))
