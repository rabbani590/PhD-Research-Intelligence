"""Research knowledge graph: papers, people, topics, methods, data, findings and gaps, each link with its source.

The graph holds only what the records state. A missing link means "not recorded", never "does not exist".
"""
from __future__ import annotations

import html
import itertools
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from .common import PhdriError, check_path, clean, need, norm_text, now, read_json, validate, write_atomic, write_table

TYPES = ("paper", "finding", "gap", "author", "institution", "journal", "topic", "method", "dataset", "patent")
LINKS = {  # record fields -> (node type, edge type)
    "topic": ("topic", "about"), "topics": ("topic", "about"), "keywords": ("topic", "about"),
    "method": ("method", "uses_method"), "methods": ("method", "uses_method"), "design": ("method", "uses_method"), "designs": ("method", "uses_method"),
    "dataset": ("dataset", "uses_dataset"), "datasets": ("dataset", "uses_dataset"), "data_links": ("dataset", "uses_dataset"),
}
CAVEAT = "Counts come from the records in this graph only. A missing link means it was not recorded, not that it does not exist."


def _listed(v):
    if v in (None, "", [], {}):
        return []
    if isinstance(v, str):
        return [x.strip() for x in re.split(r"\s*;\s*", v) if x.strip()]
    return v if isinstance(v, list) else [v]


def _year(v):
    m = re.search(r"\b(1[5-9]\d\d|20\d\d)", str(v or ""))
    return int(m[1]) if m else None


def _person(a) -> dict:
    if isinstance(a, str):
        from .citations import parse_name

        a = parse_name(a)
    fam, giv = str(a.get("family") or a.get("literal") or a.get("name") or "").strip(), str(a.get("given") or "").strip()
    m = re.search(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]", str(a.get("orcid") or a.get("ORCID") or ""), re.I)
    return {"family": fam, "given": giv, "orcid": m[0].upper() if m else None, "affiliation": a.get("affiliation") or a.get("institution")}


def _authors(v):
    if isinstance(v, str):
        v = re.split(r"\s*;\s*|\s+and\s+", v)
    return [p for p in (_person(a) for a in v or [] if a) if p["family"]]


class Builder:
    def __init__(self):
        self.nodes, self.edges, self.notes, self.alias, self.names = {}, {}, [], {}, defaultdict(set)

    def node(self, type, key, label, **attrs):
        i = f"{type}:{key}"
        n = self.nodes.setdefault(i, {"id": i, "type": type, "label": str(label).strip()[:400]})
        for k, v in attrs.items():
            if v not in (None, "", []) and not n.get(k):
                n[k] = v
        return i

    def edge(self, a, b, type, source, origin, **attrs):
        if a == b:
            return
        e = {"from": a, "to": b, "type": type, "source": str(source), "origin": origin, **{k: v for k, v in attrs.items() if v not in (None, "")}}
        old = self.edges.get((a, b, type))
        if old is None or (origin == "reader" and old["origin"] != "reader"):
            self.edges[(a, b, type)] = e

    def paper(self, r):
        from .citations import normalise_doi

        if r.get("kind") == "patent":
            i = self.node("patent", norm_text(str(r["id"])), r.get("title") or r["id"], record_id=str(r["id"]), year=_year(r.get("year")), url=r.get("url"))
            self.alias.setdefault(("id", str(r["id"])), i)
            for who in _listed(r.get("applicants")):
                self.edge(i, self.node("institution", norm_text(str(who)), who), "held_by", r["id"], "metadata")
            return i

        doi, title = normalise_doi(r.get("doi") or r.get("DOI")), str(r.get("title") or r.get("Title") or "").strip()
        rid, year = r.get("id"), _year(r.get("year"))
        t = norm_text(title)
        by_title = self.alias.get(("title", t, year)) if len(t) > 15 else None
        i = self.alias.get(("doi", doi)) if doi else None
        if i is None and by_title and not (doi and self.nodes[by_title].get("doi")):
            i = by_title
        if i is None:
            if not (doi or title or rid):
                raise PhdriError("invalid_input", "A record has no id, title or DOI.", "Give each paper at least one of them.")
            key = f"doi:{doi}" if doi else f"{t[:80]}:{year or 'nd'}" if t else f"id:{rid}"
            if not doi and t and f"paper:{key}" in self.nodes:  # the same short title: kept apart unless the records agree on more
                key += f":{rid or len(self.nodes)}"
            i = self.node("paper", key, title or rid or doi)
        n = self.nodes[i]
        for k, v in {"doi": doi, "year": year, "record_id": str(rid) if rid else None, "url": r.get("url"), "retracted": r.get("retracted") or None}.items():
            if v and not n.get(k):
                n[k] = v
        for a in [("doi", doi)] * bool(doi) + [("id", str(rid))] * bool(rid) + [("title", t, year)] * (len(t) > 15):
            if a[0] == "id" and self.alias.get(a, i) != i:
                self.notes.append(f"The id '{rid}' names two different papers. Links that use it go to the first.")
            self.alias.setdefault(a, i)
        return i

    def find(self, ref):
        from .citations import normalise_doi

        ref = str(ref).strip()
        d = normalise_doi(ref)
        return self.alias.get(("id", ref)) or (self.alias.get(("doi", d)) if d else None)

    def read(self, r, origin):
        """Everything that one record says about its paper."""
        i = self.paper(r)
        src = r.get("doi") or r.get("id") or r.get("file") or self.nodes[i]["label"][:80]
        meta = "service" if r.get("source") in ("openalex", "crossref", "pubmed", "semantic_scholar", "zotero") else "metadata"
        for p in _authors(r.get("authors")):
            full = ", ".join(filter(None, [p["family"], p["given"]]))
            a = self.node("author", f"orcid:{p['orcid']}" if p["orcid"] else norm_text(full), full, orcid=p["orcid"])
            self.names[norm_text(p["family"])].add((norm_text(p["given"]), a))
            self.edge(i, a, "authored_by", src, meta)
            for inst in _listed(p["affiliation"]):
                self.edge(a, self.node("institution", norm_text(str(inst)), inst), "affiliated_with", src, meta)
        if r.get("container"):
            self.edge(i, self.node("journal", norm_text(str(r["container"])), r["container"]), "published_in", src, meta)
        for field, (kind, link) in LINKS.items():
            for v in _listed(r.get(field)):
                page = v.get("page") if isinstance(v, dict) else None
                if isinstance(v, dict):
                    if field == "datasets" and "text" in v:  # a sentence from the paper analyser is not a dataset name
                        continue
                    v = v.get("name") or v.get("design") or v.get("label")
                if v and norm_text(str(v)):
                    self.edge(i, self.node(kind, norm_text(str(v)), v), link, src, origin, page=page)
        for k, v in enumerate(_listed(r.get("findings") if r.get("findings") else r.get("results")), 1):
            v = v if isinstance(v, dict) else {"text": str(v)}
            if v.get("text"):
                f = self.node("finding", f"{i.split(':', 1)[1]}#{v.get('id') or k}", v["text"], outcome=v.get("outcome"), direction=v.get("direction"), year=self.nodes[i].get("year"))
                if v.get("id"):
                    self.alias.setdefault(("id", str(v["id"])), f)
                self.edge(i, f, "reports", src, origin, page=v.get("page"))
        for v in _listed(r.get("gaps")):
            v = v if isinstance(v, dict) else {"text": str(v)}
            self.edge(i, self.node("gap", norm_text(v["text"])[:120], v["text"]), "addresses", src, origin, page=v.get("page"))
        return i

    def relate(self, r, i):
        for ref in _listed(r.get("cites")):
            j = self.find(ref)
            if j:
                self.edge(i, j, "cites", r.get("doi") or r.get("id") or "record", "metadata")
            else:
                self.nodes[i].setdefault("references", [])
                if str(ref) not in self.nodes[i]["references"]:
                    self.nodes[i]["references"].append(str(ref))
        for kind in ("supports", "contradicts"):
            for v in _listed(r.get(kind)):
                self.link(i, kind, v if isinstance(v, dict) else {"target": v}, r)

    def link(self, i, kind, v, r=None):
        j = self.find(v.get("target") or v.get("to") or "")
        if j is None:
            self.notes.append(f"'{kind}' link to '{v.get('target') or v.get('to')}' was left out: no such record.")
            return
        a = self.find(v["from"]) if v.get("from") else i
        if a is None:
            self.notes.append(f"'{kind}' link from '{v['from']}' was left out: no such record.")
            return
        if not (v.get("page") or v.get("basis")):
            self.notes.append(f"The '{kind}' link from '{self.nodes[a]['label'][:60]}' has no page or basis. Check it before relying on it.")
        self.edge(a, j, kind, v.get("source") or (r or {}).get("doi") or (r or {}).get("id") or "relation list", "reader", page=v.get("page"), basis=v.get("basis"))

    def ambiguous(self):
        """Names that could be one person. They are reported, never merged."""
        out = []
        for fam, people in self.names.items():
            for (g1, a), (g2, b) in itertools.combinations(sorted(people), 2):
                if a == b:
                    continue
                w1, w2 = g1.split(), g2.split()
                fits = all(x == y or x == y[:1] or y == x[:1] for x, y in zip(w1, w2))
                if g1 == g2 or fits:
                    out.append({"names": [self.nodes[a]["label"], self.nodes[b]["label"]], "ids": [a, b],
                                "reason": "same name, different or missing ORCID" if g1 == g2 else "same family name and compatible initials"})
        return out


def _records(path) -> tuple[list[dict], list[dict], str]:
    p = check_path(path)
    if p.suffix.lower() == ".bib":
        from .citations import load_references

        return load_references(p), [], "metadata"
    if p.suffix.lower() != ".json":
        raise PhdriError("unsupported_type", f"'{p.suffix}' cannot be read as records.", "Use .bib, or .json from search papers, paper batch, a CSL export or a coded study list.")
    d = read_json(p)
    if isinstance(d, dict) and d.get("ok") and isinstance(d.get("result"), dict):
        d = d["result"]  # output of a command, saved as it was
    rel = d.get("relations") or [] if isinstance(d, dict) else []
    if isinstance(d, dict):
        d = next((d[k] for k in ("records", "papers", "studies", "unique", "references", "items") if isinstance(d.get(k), list)), None)
    if not isinstance(d, list) or not all(isinstance(r, dict) for r in d):
        raise PhdriError("invalid_input", f"'{p.name}' holds no list of records.", "Expected a list, or an object with records, papers, studies or references.")
    if d and any("title-short" in r or "issued" in r or "container-title" in r for r in d):
        from .citations import from_csl

        extra = [{k: v for k, v in r.items() if k in LINKS or k in ("findings", "gaps", "cites", "supports", "contradicts")} for r in d]
        d = [{**from_csl(r), **x} for r, x in zip(d, extra)]
    draft = any(r.get("status") == "draft_unverified" for r in d)
    return d, rel, "draft" if draft else "reader"


def build(files: list, out=None) -> dict:
    """Merge record files into one graph."""
    b, sources, todo, rels = Builder(), [], [], []
    for f in files:
        recs, rel, origin = _records(f)
        sources.append({"file": Path(f).name, "records": len(recs), "origin": origin})
        todo += [(r, b.read(r, origin)) for r in recs]
        rels += rel
    if not b.nodes:
        raise PhdriError("invalid_input", "The files hold no records.")
    for r, i in todo:
        b.relate(r, i)
    for v in rels:
        if not isinstance(v, dict):
            raise PhdriError("invalid_input", "Every relation must be an object with from, type and to.")
        if v.get("type") not in ("supports", "contradicts", "cites"):
            raise PhdriError("invalid_input", f"Unknown relation type '{v.get('type')}'.", "Use supports, contradicts or cites, with from and to.")
        b.link(None, v["type"], v)
    amb = b.ambiguous()
    if any(s["origin"] == "draft" for s in sources):
        b.notes.append("Links with origin 'draft' come from pattern-based extraction. Check them on the page.")
    g = {"schema_version": 1, "created": now(), "sources": sources, "notes": list(dict.fromkeys(b.notes)), "ambiguous_authors": amb,
         "nodes": list(b.nodes.values()), "edges": list(b.edges.values())}
    validate(g, "graph")
    res = {**summary(g), "ambiguous_authors": amb, "notes": g["notes"] + ([f"{len(amb)} pair(s) of author names may be the same person. They were not merged. Add an ORCID to settle it."] if amb else [])}
    if out:
        res["file"] = str(save(g, out))
    else:
        res["graph"] = g
    return clean(res)


def save(g, out) -> Path:
    p = check_path(out, must_exist=False)
    if p.suffix.lower() != ".json":
        raise PhdriError("bad_format", "A graph is saved as .json.", "Use graph export for .graphml, .csv or .html.")
    return write_atomic(p, json.dumps(clean(g), indent=1, ensure_ascii=False))


def load(path) -> dict:
    g = validate(read_json(path), "graph")
    ids = {n["id"] for n in g["nodes"]}
    bad = [e for e in g["edges"] if e["from"] not in ids or e["to"] not in ids]
    if bad or len(ids) < len(g["nodes"]):
        raise PhdriError("invalid_input", "The graph has repeated ids or links to nodes that do not exist.", "Build it again from its records.")
    return g


def _nx(g, directed=False):
    nx = need("networkx")
    G = nx.DiGraph() if directed else nx.Graph()
    G.add_nodes_from((n["id"], n) for n in g["nodes"])
    G.add_edges_from((e["from"], e["to"]) for e in g["edges"])
    return G


def summary(g) -> dict:
    papers = [n for n in g["nodes"] if n["type"] == "paper"]
    years = [n["year"] for n in papers if n.get("year")]
    linked = {x for e in g["edges"] for x in (e["from"], e["to"])}
    return {"nodes": len(g["nodes"]), "edges": len(g["edges"]), "by_type": dict(Counter(n["type"] for n in g["nodes"]).most_common()), "by_link": dict(Counter(e["type"] for e in g["edges"]).most_common()),
            "by_origin": dict(Counter(e["origin"] for e in g["edges"]).most_common()), "years": [min(years), max(years)] if years else None,
            "papers_without_year": len(papers) - len(years), "unlinked_nodes": len(g["nodes"]) - len(linked)}


def stats(g) -> dict:
    nx = need("networkx")
    G = _nx(g)
    parts = sorted((len(c) for c in nx.connected_components(G)), reverse=True)
    cov = {k: sum(1 for n in g["nodes"] if n["type"] == "paper" and any(e["from"] == n["id"] and e["type"] == k for e in g["edges"])) for k in ("cites", "about", "uses_method", "uses_dataset", "reports")}
    return {**summary(g), "components": len(parts), "largest_component": parts[0] if parts else 0, "papers_with": cov, "ambiguous_authors": g.get("ambiguous_authors", []), "notes": g.get("notes", []) + [CAVEAT]}


def resolve(g, ref, type=None) -> dict:
    """Find one node by id, DOI, record id or label. A vague name is refused with suggestions."""
    ns = [n for n in g["nodes"] if type in (None, n["type"])]
    key, low = norm_text(ref), str(ref).strip().lower()
    for test in (lambda n: n["id"].lower() == low, lambda n: low.endswith(str(n.get("doi")).lower()) and n.get("doi"), lambda n: str(n.get("record_id", "")).lower() == low,
                 lambda n: norm_text(n["label"]) == key, lambda n: key and key in norm_text(n["label"])):
        hit = [n for n in ns if test(n)]
        if len(hit) == 1:
            return hit[0]
        if hit:
            raise PhdriError("ambiguous_node", f"'{ref}' fits {len(hit)} nodes.", "Give one id: " + "; ".join(n["id"] for n in hit[:8]))
    raise PhdriError("unknown_node", f"Nothing in the graph matches '{ref}'.", "Use graph stats to see what the graph holds.")


def _brief(n):
    return {k: n[k] for k in ("id", "type", "label", "year") if n.get(k)}


def neighbours(g, ref, link=None) -> dict:
    n, by = resolve(g, ref), {x["id"]: x for x in g["nodes"]}
    out = [{"link": e["type"], "direction": "out" if e["from"] == n["id"] else "in", **_brief(by[e["to"] if e["from"] == n["id"] else e["from"]]),
            **{k: e[k] for k in ("source", "origin", "page", "basis") if k in e}} for e in g["edges"] if n["id"] in (e["from"], e["to"]) and link in (None, e["type"])]
    return {"node": n, "links": out, "count": len(out), "note": CAVEAT}


def path(g, a, b) -> dict:
    nx = need("networkx")
    x, y, by = resolve(g, a), resolve(g, b), {n["id"]: n for n in g["nodes"]}
    try:
        p = nx.shortest_path(_nx(g), x["id"], y["id"])
    except nx.NetworkXNoPath:
        return {"connected": False, "from": _brief(x), "to": _brief(y), "note": "No chain of recorded links joins them. " + CAVEAT}
    pick = lambda u, v: next(e for e in g["edges"] if {e["from"], e["to"]} == {u, v})
    return {"connected": True, "length": len(p) - 1, "nodes": [_brief(by[i]) for i in p], "links": [{k: v for k, v in pick(u, v).items()} for u, v in zip(p, p[1:])],
            "note": "One shortest chain. A chain of links is not an argument or a causal path."}


def shared(g, by_type, least=2) -> dict:
    """Papers grouped by the method, dataset, topic, author or journal that they have in common."""
    ok = {"author", "journal", "topic", "method", "dataset", "gap"}
    if by_type not in ok:
        raise PhdriError("invalid_input", f"Papers cannot be grouped by '{by_type}'.", "Use: " + ", ".join(sorted(ok)))
    by, got = {n["id"]: n for n in g["nodes"]}, defaultdict(list)
    for e in g["edges"]:
        if by[e["from"]]["type"] == "paper" and by[e["to"]]["type"] == by_type:
            got[e["to"]].append(e["from"])
    rows = [{"shared": by[k]["label"], "id": k, "papers": [_brief(by[p]) for p in v], "count": len(v)} for k, v in got.items() if len(v) >= least]
    return {"by": by_type, "groups": sorted(rows, key=lambda r: (-r["count"], r["shared"])), "note": CAVEAT}


def _refs(g) -> dict:
    out = {n["id"]: set(n.get("references") or []) for n in g["nodes"] if n["type"] == "paper"}
    for e in g["edges"]:
        if e["type"] == "cites":
            out.setdefault(e["from"], set()).add(e["to"])
    return {k: v for k, v in out.items() if v}


def related(g, how="coupling", least=2, top=30) -> dict:
    """coupling: papers that cite the same works. cocitation: works cited together by papers in the graph."""
    refs, by, count = _refs(g), {n["id"]: n for n in g["nodes"]}, Counter()
    if how not in ("coupling", "cocitation"):
        raise PhdriError("invalid_input", f"Unknown measure '{how}'.", "Use coupling or cocitation.")
    if not refs:
        raise PhdriError("no_citations", "The graph has no citation links.", "Add 'cites' lists to the records, or run graph cite to fetch them from OpenAlex.")
    skipped = 0
    if how == "cocitation":
        for v in refs.values():
            if len(v) > 400:  # pairs grow with the square; long reference lists say little about any pair
                skipped += 1
                continue
            count.update(itertools.combinations(sorted(v), 2))
    else:
        where = defaultdict(list)
        for k, v in refs.items():
            for r in v:
                where[r].append(k)
        for v in where.values():
            if len(v) <= 400:
                count.update(itertools.combinations(sorted(v), 2))
    name = lambda i: _brief(by[i]) if i in by else {"id": i, "label": "outside this graph"}
    rows = []
    for (a, b), n in sorted(count.items(), key=lambda x: (-x[1], x[0])):
        if n < least or len(rows) >= top:
            break
        rows.append({"a": name(a), "b": name(b), "shared": n, **({"strength": round(n / (len(refs[a]) * len(refs[b])) ** .5, 3)} if how == "coupling" else {})})
    return {"measure": how, "papers_with_references": len(refs), "papers": sum(n["type"] == "paper" for n in g["nodes"]), "pairs": rows, "skipped_long_lists": skipped,
            "note": "Shared references suggest related subject matter, not agreement. Papers without recorded references cannot appear."}


def collaboration(g, top=30) -> dict:
    nx = need("networkx")
    by, per, W = {n["id"]: n for n in g["nodes"]}, defaultdict(list), Counter()
    for e in g["edges"]:
        if e["type"] == "authored_by":
            per[e["from"]].append(e["to"])
    for v in per.values():
        if len(v) <= 50:
            W.update(itertools.combinations(sorted(set(v)), 2))
    papers = Counter(a for v in per.values() for a in set(v))
    G = nx.Graph()
    G.add_nodes_from(papers)
    G.add_edges_from(W)
    return {"authors": len(papers), "pairs": [{"authors": [by[a]["label"], by[b]["label"]], "papers": n} for (a, b), n in W.most_common(top)],
            "most_papers": [{"author": by[a]["label"], "papers": n} for a, n in papers.most_common(10)], "groups": sorted((len(c) for c in nx.connected_components(G)), reverse=True)[:10],
            "left_out": sum(len(v) > 50 for v in per.values()), "ambiguous_authors": g.get("ambiguous_authors", []),
            "note": "Unmerged name variants split one person's work, and shared names can join two people. Papers with over 50 authors form no pairs."}


def communities(g, seed=0, resolution=1.0) -> dict:
    nx = need("networkx")
    G = _nx(g)
    G.remove_nodes_from([n for n, d in dict(G.degree()).items() if not d])
    if G.number_of_edges() < 3:
        raise PhdriError("too_small", "The graph has too few links to look for groups.")
    groups = nx.community.louvain_communities(G, seed=seed, resolution=resolution)
    other = nx.community.louvain_communities(G, seed=seed + 1, resolution=resolution)
    q = nx.community.modularity(G, groups)
    by, rows = {n["id"]: n for n in g["nodes"]}, []
    for k, c in enumerate(sorted(groups, key=lambda c: (-len(c), min(c))), 1):
        lead = lambda t: [by[i]["label"] for i in sorted((i for i in c if by[i]["type"] == t), key=lambda i: (-G.degree(i), i))[:4]]
        rows.append({"group": k, "size": len(c), "papers": sum(by[i]["type"] == "paper" for i in c), "topics": lead("topic"), "methods": lead("method"), "example_papers": lead("paper")})
    return {"method": "Louvain", "seed": seed, "resolution": resolution, "modularity": round(q, 3), "groups": rows, "groups_with_another_seed": len(other),
            "note": "Groups are a way of looking at the links, not schools of thought. They change with the seed, the resolution and which papers were collected."
                    + (" Modularity is below 0.3, so the grouping is weak." if q < .3 else "")}


def central(g, type="paper", top=15) -> dict:
    nx = need("networkx")
    if type not in TYPES:
        raise PhdriError("invalid_input", f"Unknown node type '{type}'.", "Use: " + ", ".join(TYPES))
    G, D = _nx(g), nx.DiGraph([(e["from"], e["to"]) for e in g["edges"] if e["type"] == "cites"])
    ns = [n for n in g["nodes"] if n["type"] == type]
    big = G.number_of_nodes() > 1500
    bt = nx.betweenness_centrality(G, k=300 if big else None, seed=0)
    rows = [{**_brief(n), "links": G.degree(n["id"]), "betweenness": round(bt[n["id"]], 4), **({"cited_in_graph": D.in_degree(n["id"]) if n["id"] in D else 0} if type == "paper" else {})} for n in ns]
    rows.sort(key=lambda r: (-r.get("cited_in_graph", 0), -r["links"], r["id"]))
    return {"type": type, "ranking": rows[:top], "betweenness": "estimated from 300 nodes" if big else "exact",
            "note": "Centrality is not quality. It reflects age, field size, what was searched and how fully each record was coded. Do not use it to weigh evidence or to judge people."}


def themes(g, dimension="topic", window=3, least=5) -> dict:
    """Papers per year for each topic, method or dataset, as a share of that year's papers."""
    if dimension not in ("topic", "method", "dataset"):
        raise PhdriError("invalid_input", "Themes are followed by topic, method or dataset.")
    if window < 1:
        raise PhdriError("invalid_input", "The window must be 1 year or more.")
    by = {n["id"]: n for n in g["nodes"]}
    total = Counter(n["year"] for n in g["nodes"] if n["type"] == "paper" and n.get("year"))
    if not total:
        raise PhdriError("no_years", "No paper in the graph has a year.", "Add years to the records.")
    count = defaultdict(Counter)
    for e in g["edges"]:
        if by[e["from"]]["type"] == "paper" and by[e["to"]]["type"] == dimension and by[e["from"]].get("year"):
            count[e["to"]][by[e["from"]]["year"]] += 1
    last = max(total)
    new = {y for y in total if y > last - window}
    base_new, base_old = sum(total[y] for y in new), sum(v for y, v in total.items() if y not in new)
    rows = []
    for t, c in count.items():
        a, b = sum(c[y] for y in new), sum(v for y, v in c.items() if y not in new)
        s_new, s_old = a / base_new, b / base_old if base_old else None
        if base_new < 10 or base_old < 10 or a + b < least:
            state = "too few papers to say"
        elif a >= least and s_new >= 2 * s_old:
            state = "emerging in this set"
        elif b >= least and s_new <= s_old / 2:
            state = "declining in this set"
        else:
            state = "no clear change"
        rows.append({"theme": by[t]["label"], "papers": a + b, "per_year": {y: {"count": c[y], "share": round(c[y] / total[y], 3)} for y in sorted(total) if c[y]},
                     "recent_share": round(s_new, 3), "earlier_share": None if s_old is None else round(s_old, 3), "state": state})
    rows.sort(key=lambda r: (-r["papers"], r["theme"]))
    return {"dimension": dimension, "papers_per_year": dict(sorted(total.items())), "recent_years": sorted(new), "themes": rows,
            "rule": f"Emerging: at least {least} papers in the recent years and at least twice the earlier share, with 10 or more papers in each period.",
            "note": f"Shares are of the papers collected here, so a change in the search looks like a change in the field. {last} may be incomplete."}


def contradictions(g) -> dict:
    """Disagreements that a reader recorded, and pairs of findings coded with opposite directions."""
    by = {n["id"]: n for n in g["nodes"]}
    home = {e["to"]: (by[e["from"]], e.get("page")) for e in g["edges"] if e["type"] == "reports"}

    def side(i):
        p, page = home.get(i, (by[i], None))
        return {"paper": p["label"], "paper_id": p["id"], "year": p.get("year"), "finding": by[i]["label"] if by[i]["type"] == "finding" else None, "page": page}

    known = [{"a": side(e["from"]), "b": side(e["to"]), "basis": e.get("basis"), "page": e.get("page"), "source": e["source"]} for e in g["edges"] if e["type"] == "contradicts"]
    sign = {"positive": 1, "increase": 1, "+": 1, "negative": -1, "decrease": -1, "-": -1, "none": 0, "null": 0, "no difference": 0, "0": 0}
    coded, bad = defaultdict(list), []
    for n in g["nodes"]:
        if n["type"] == "finding" and n.get("outcome") and n.get("direction") is not None:
            d = sign.get(str(n["direction"]).strip().lower())
            coded[norm_text(str(n["outcome"]))].append((n, d)) if d is not None else bad.append(n["direction"])
    cand = []
    for o, items in coded.items():
        for (a, x), (b, y) in itertools.combinations(items, 2):
            if x != y and side(a["id"])["paper_id"] != side(b["id"])["paper_id"]:
                cand.append({"outcome": a["outcome"], "kind": "opposite directions" if x * y < 0 else "effect against no clear effect", "a": side(a["id"]), "b": side(b["id"])})
    cand.sort(key=lambda c: c["kind"] != "opposite directions")
    return {"recorded": known, "candidates": cand[:100], "candidate_total": len(cand), "unknown_directions": sorted(set(map(str, bad))),
            "note": "Candidates are findings that were coded with different directions for one outcome. Compare population, measure, design and precision before calling it a contradiction. "
                    "A non-significant result does not contradict a significant one by itself."}


def select(g, types=None, from_year=None, to_year=None, links=None, around=None, steps=1) -> dict:
    bad = [t for t in types or [] if t not in TYPES]
    if bad:
        raise PhdriError("invalid_input", f"Unknown node type(s): {bad}", "Use: " + ", ".join(TYPES))
    edges = [e for e in g["edges"] if not links or e["type"] in links]
    keep = {n["id"] for n in g["nodes"]}
    if from_year or to_year:
        ok = lambda n: n.get("year") and (not from_year or n["year"] >= from_year) and (not to_year or n["year"] <= to_year)
        out = {n["id"] for n in g["nodes"] if n["type"] in ("paper", "finding") and not ok(n)}
        keep -= out
        touched = {e["to"] for e in edges} | {e["from"] for e in edges}
        live = {x for e in edges if e["from"] in keep and e["to"] in keep for x in (e["from"], e["to"])}
        keep -= touched - live  # topics and authors that only belonged to excluded papers
    if around:
        seen = {resolve(g, around)["id"]}
        for _ in range(steps):
            seen |= {b for e in edges for a, b in ((e["from"], e["to"]), (e["to"], e["from"])) if a in seen}
        keep &= seen
    if types:
        keep &= {n["id"] for n in g["nodes"] if n["type"] in types}
    new = {**g, "nodes": [n for n in g["nodes"] if n["id"] in keep], "edges": [e for e in edges if e["from"] in keep and e["to"] in keep]}
    if not new["nodes"]:
        raise PhdriError("empty_result", "No node fits these limits.")
    return new


def add_citations(g) -> dict:
    """Fetch reference lists from OpenAlex for papers that have a DOI. Only DOIs are sent."""
    from integrations import http, openalex

    from .citations import normalise_doi

    papers = [n for n in g["nodes"] if n["type"] == "paper"]
    todo = [n for n in papers if n.get("doi") and not re.search(r"[|,\s]", n["doi"])]
    if not todo:
        raise PhdriError("no_doi", "No paper in the graph has a DOI that can be looked up.")
    got: dict = {}
    for k in range(0, len(todo), 50):
        part = todo[k:k + 50]
        rep = http.get_json(f"{openalex.BASE}/works", {"filter": "doi:" + "|".join(n["doi"] for n in part), "select": "id,doi,referenced_works", "per_page": 50}, openalex._headers(), service="OpenAlex")
        got |= {normalise_doi(w.get("doi")): w for w in rep.get("results", [])}
    home = {got[n["doi"]]["id"]: n["id"] for n in todo if n["doi"] in got}
    have, new = {(e["from"], e["to"]) for e in g["edges"] if e["type"] == "cites"}, 0
    empty = []
    for n in todo:
        w = got.get(n["doi"])
        if not w:
            continue
        refs = w.get("referenced_works") or []
        if not refs:
            empty.append(n["label"])
        for r in refs:
            if r in home and home[r] != n["id"]:
                if (n["id"], home[r]) not in have:
                    g["edges"].append({"from": n["id"], "to": home[r], "type": "cites", "source": w["id"], "origin": "service"})
                    new += 1
            elif r not in home and r not in n.setdefault("references", []):
                n["references"].append(r)
    missing = [n["label"] for n in papers if n.get("doi") not in got]
    g.setdefault("sources", []).append({"service": "OpenAlex", "date": now(), "papers_found": len(home)})
    return {"looked_up": len(todo), "found": len(home), "links_added": new, "not_found": missing, "no_reference_list": empty,
            "note": "OpenAlex reference lists are incomplete for some publishers, older works and other languages. A missing link does not show that a paper is not cited."}


# ---------- export ----------

def export(g, out) -> dict:
    p = check_path(out, must_exist=False)
    ext = p.suffix.lower()
    if ext == ".json":
        return {"file": str(save(g, p))}
    if ext == ".csv":
        q = p.with_name(p.stem + "-links.csv")
        return {"file": str(write_table([{k: n.get(k) for k in ("id", "type", "label", "year", "doi")} for n in g["nodes"]], p)),
                "links_file": str(write_table([{k: e.get(k) for k in ("from", "to", "type", "source", "origin", "page", "basis")} for e in g["edges"]], q))}
    if ext == ".graphml":
        nx = need("networkx")
        G = nx.MultiDiGraph()
        xml = lambda v: re.sub(r"[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", "", v) if isinstance(v, str) else v
        flat = lambda d, skip: {k: xml(v if isinstance(v, (str, int, float)) else json.dumps(v, ensure_ascii=False)) for k, v in d.items() if k not in skip and v is not None}
        for n in g["nodes"]:
            G.add_node(xml(n["id"]), **flat(n, ("id",)))
        for e in g["edges"]:
            G.add_edge(xml(e["from"]), xml(e["to"]), **flat(e, ("from", "to")))
        return {"file": str(write_atomic(p, "\n".join(nx.generate_graphml(G)) + "\n")), "note": "Opens in Gephi, Cytoscape and yEd."}
    if ext == ".html":
        return view(g, p)
    raise PhdriError("bad_format", f"Cannot export '{ext}'.", "Use .json, .csv, .graphml or .html.")


def view(g, out, limit=300, title="Research knowledge graph") -> dict:
    """A self-contained page: map, search, filter, details and a table. It loads nothing from the network."""
    nx = need("networkx")
    G = _nx(g)
    keep = sorted(G.nodes, key=lambda i: (-G.degree(i), i))[:limit]
    H = G.subgraph(keep)
    # Lay out each connected part, so that separate parts do not drift apart and squash the rest.
    pos, x0, y0, row = {}, 0.0, 0.0, 0.0
    parts = sorted(nx.connected_components(H), key=lambda c: (-len(c), min(c)))
    wide = max(2.0, sum(len(c) ** .5 for c in parts) ** .5 * 2.2, len(parts[0]) ** .5)
    for c in parts:
        size = len(c) ** .5
        if x0 and x0 + size > wide:
            x0, y0, row = 0.0, y0 + row + .7, 0.0
        q = nx.spring_layout(nx.Graph(H.subgraph(sorted(c))), seed=1, iterations=120, k=1.6 / size) if len(c) > 1 else {next(iter(c)): (0, 0)}
        for i, (a, b) in q.items():
            pos[i] = [round(x0 + size * (float(a) + 1) / 2, 4), round(y0 + size * (float(b) + 1) / 2, 4)]
        x0, row = x0 + size + .7, max(row, size)
    by = {n["id"]: n for n in g["nodes"]}
    idx = {i: k for k, i in enumerate(keep)}
    data = {"nodes": [{"t": by[i]["type"], "l": by[i]["label"], "y": by[i].get("year"), "d": by[i].get("doi"), "x": pos[i][0], "z": pos[i][1], "n": G.degree(i)} for i in keep],
            "edges": [[idx[e["from"]], idx[e["to"]], e["type"], e["source"], e["origin"], e.get("page"), e.get("basis")] for e in g["edges"] if e["from"] in idx and e["to"] in idx]}
    cut = f"Showing the {len(keep)} most linked of {len(g['nodes'])} nodes. " if len(keep) < len(g["nodes"]) else ""
    # "<" is escaped so that text from papers can never close the script element
    blob = json.dumps(clean(data), ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    page = (Path(__file__).with_name("kgraph_view.html").read_text(encoding="utf-8").replace("__TITLE__", html.escape(title)).replace("__NOTE__", html.escape(cut + CAVEAT)).replace("__DATA__", blob))
    return {"file": str(write_atomic(out, page)), "nodes_shown": len(keep), "nodes_total": len(g["nodes"]), "note": "Open it in a browser. It works without a connection."}
