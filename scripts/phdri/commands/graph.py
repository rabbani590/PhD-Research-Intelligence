"""phd.py graph: the research knowledge graph."""


def register(group, cmd, A):
    from phdri.common import clean

    def on(fn):
        def go(a):
            from phdri import kgraph

            return clean(fn(kgraph, kgraph.load(a.graph), a))
        return go

    def cite(k, g, a):
        r = k.add_citations(g)
        return {**r, "file": str(k.save(g, a.out))}

    def pick(k, g, a):
        new = k.select(g, a.type, a.from_year, a.to_year, a.link, a.around, a.steps)
        return {**k.summary(new), "file": str(k.save(new, a.out))}

    def build(a):
        from phdri import kgraph

        return kgraph.build(a.files, a.out)

    graph, top = A("graph"), A("--top", type=int, default=15)
    g = group("graph", "Research knowledge graph")
    cmd(g, "build", "Build a graph from record files", build, A("files", nargs="+"), A("--out", required=True))
    cmd(g, "cite", "Add citation links from OpenAlex", on(cite), graph, A("--out", required=True))
    cmd(g, "stats", "Describe a graph", on(lambda k, g, a: k.stats(g)), graph)
    cmd(g, "neighbours", "List what a node is linked to", on(lambda k, g, a: k.neighbours(g, a.node, a.link)), graph, A("node"), A("--link"))
    cmd(g, "path", "Find a chain of links between two nodes", on(lambda k, g, a: k.path(g, a.start, a.end)), graph, A("start"), A("end"))
    cmd(g, "shared", "Group papers by what they share", on(lambda k, g, a: k.shared(g, a.by, a.least)), graph, A("--by", required=True), A("--least", type=int, default=2))
    cmd(g, "related", "Pairs related through citations", on(lambda k, g, a: k.related(g, a.how, a.least, a.top)), graph, A("--how", default="coupling", choices=["coupling", "cocitation"]), A("--least", type=int, default=2), top)
    cmd(g, "authors", "Collaboration network", on(lambda k, g, a: k.collaboration(g, a.top)), graph, top)
    cmd(g, "communities", "Groups of closely linked nodes", on(lambda k, g, a: k.communities(g, a.seed, a.resolution)), graph, A("--seed", type=int, default=0), A("--resolution", type=float, default=1.0))
    cmd(g, "central", "Most linked nodes of one type", on(lambda k, g, a: k.central(g, a.type, a.top)), graph, A("--type", default="paper"), top)
    cmd(g, "themes", "Follow themes over the years", on(lambda k, g, a: k.themes(g, a.by, a.window, a.least)), graph, A("--by", default="topic"), A("--window", type=int, default=3), A("--least", type=int, default=5))
    cmd(g, "contradictions", "Findings that disagree", on(lambda k, g, a: k.contradictions(g)), graph)
    cmd(g, "filter", "Save a part of the graph", on(pick), graph, A("--type", action="append"), A("--link", action="append"), A("--from-year", type=int), A("--to-year", type=int), A("--around"), A("--steps", type=int, default=1), A("--out", required=True))
    cmd(g, "export", "Write .html, .graphml, .csv or .json", on(lambda k, g, a: k.export(g, a.out)), graph, A("--out", required=True))
