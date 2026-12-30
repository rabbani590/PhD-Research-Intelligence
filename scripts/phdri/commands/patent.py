"""phd.py patent: patent information."""


def register(group, cmd, A):
    def m():
        from phdri import patent

        return patent

    def js(path):
        from phdri.common import read_json

        return read_json(path)

    def text(path):
        from phdri.documents import full_text, load

        return full_text(load(path))

    def search(a):
        from integrations.uspto import search as go

        return go(a.query, a.limit)

    def families(a):
        r = m().families(m().load(a.file)[0])
        r.pop("of")
        return r

    f, out = A("file"), A("--out", required=True)
    g = group("patent", "Patent information, without legal opinions")
    cmd(g, "plan", "Search strings for patent databases", lambda a: m().search_plan(js(a.file)), f)
    cmd(g, "search", "Search US applications at the USPTO (needs USPTO_API_KEY)", search, A("query"), A("--limit", type=int, default=25))
    cmd(g, "landscape", "Applicants, classes, countries and years in search exports", lambda a: m().landscape(a.files, a.out, a.today), A("files", nargs="+"), A("--out"), A("--today", metavar="DATE"))
    cmd(g, "records", "Patents as records for graph build", lambda a: m().for_graph(a.files, a.out), A("files", nargs="+"), out)
    cmd(g, "families", "Group documents of one family", families, f)
    cmd(g, "claims", "Split a claim set into independent and dependent claims", lambda a: m().claims(text(a.file)), f)
    cmd(g, "compare", "Put invention features beside claim elements", lambda a: m().compare(js(a.file), {__import__("pathlib").Path(c).name: text(c) for c in a.claims}), f, A("--claims", nargs="+", required=True))
    cmd(g, "disclosure", "Draft an invention disclosure", lambda a: m().disclosure(js(a.file), a.out, a.today), f, out, A("--today", metavar="DATE"))
