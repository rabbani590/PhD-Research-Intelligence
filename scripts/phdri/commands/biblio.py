"""phd.py biblio: bibliometrics."""


def register(group, cmd, A):
    def m():
        from phdri import biblio

        return biblio

    def cuts(t):
        from phdri.common import PhdriError

        try:
            return [int(x) for x in t.split(",")]
        except ValueError as exc:
            raise PhdriError("invalid_input", "Give years separated by commas.") from exc

    files, words = A("files", nargs="+"), A("--words", metavar="FILE", help="JSON list of variants and preferred terms")
    least, top, seed = A("--least", type=int, default=2), A("--top", type=int, default=100), A("--seed", type=int, default=0)
    g = group("biblio", "Bibliometric analysis")
    cmd(g, "fetch", "Collect records from OpenAlex", lambda a: m().fetch(a.query, a.out, a.limit, a.from_year, a.to_year), A("query"), A("--out", required=True), A("--limit", type=int, default=200), A("--from-year", type=int), A("--to-year", type=int))
    cmd(g, "overview", "Growth, authors, journals, countries, citations", lambda a: m().overview(m().load(a.files, a.words), a.today), files, words, A("--today", metavar="DATE"))
    cmd(g, "laws", "Lotka's law and Bradford's zones", lambda a: m().laws(m().load(a.files, a.words)), files, words)
    cmd(g, "network", "Co-words, co-authors, countries, co-citation or coupling", lambda a: m().network(m().load(a.files, a.words), a.kind, a.least, a.top, a.seed, a.out), files, A("--kind", default="terms", choices=["terms", "authors", "countries", "references", "coupling"]), words, least, top, seed, A("--out", help=".txt for VOSviewer, .gexf for Gephi, .csv"))
    cmd(g, "evolution", "Themes over periods", lambda a: m().evolution(m().load(a.files, a.words), cuts(a.cuts), a.least, seed=a.seed), files, A("--cuts", required=True, metavar="YEARS"), words, least, seed)
