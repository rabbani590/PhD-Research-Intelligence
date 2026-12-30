"""Bibliometrics: a described set of records, its growth, authorship, journals, terms, collaboration and shared references.

Counts describe the set that was collected. They do not measure the quality of a paper, a person or an institution.
"""
from __future__ import annotations

import csv
import io
import itertools
import json
import math
import re
from collections import Counter, defaultdict

from .common import PhdriError, check_path, clean, need, norm_text, now, read_json, write_atomic, write_table

NOTE = "Citation counts depend on field, age, language, database and document type. They are not a measure of quality, and must not be used alone to judge a paper, a person or an institution."
_COUNTRY = {"usa": "United States", "u.s.a": "United States", "united states of america": "United States", "us": "United States", "uk": "United Kingdom", "england": "United Kingdom", "scotland": "United Kingdom", "wales": "United Kingdom", "north ireland": "United Kingdom", "northern ireland": "United Kingdom", "peoples r china": "China",
            "people's republic of china": "China", "pr china": "China", "p.r. china": "China", "russian federation": "Russia", "south korea": "South Korea", "republic of korea": "South Korea", "korea": "South Korea", "turkiye": "Türkiye", "turkey": "Türkiye", "viet nam": "Vietnam", "czech republic": "Czechia", "the netherlands": "Netherlands", "u arab emirates": "United Arab Emirates", "iran, islamic republic of": "Iran"}


def _country(text: str) -> str | None:
    last = re.sub(r"[.\s]+$", "", str(text).split(",")[-1].strip())
    last = re.sub(r"^[A-Z]{2} \d{5}(?:-\d{4})? USA$|^[A-Z]{2} USA$", "USA", last)
    if not last or re.search(r"\d", last) or len(last) > 40:
        return None
    return _COUNTRY.get(last.lower(), last)


def _refkey(r: str) -> str | None:
    """One key for one cited work: its DOI, or first author, year and the start of the source."""
    from .citations import normalise_doi

    m = re.search(r"10\.\d{4,9}/[^\s;,\]]+", r)
    if m and (d := normalise_doi(m[0])):
        return "doi:" + d
    if re.match(r"https?://openalex\.org/W\d+", r):
        return r
    y = re.search(r"\b(1[89]\d\d|20\d\d)\b", r)
    who = re.match(r"\s*([^\W\d_][\w'’ -]+)", r)
    if not y or not who:
        return None
    parts = [p.strip() for p in r.split(",")]
    src = parts[2] if len(parts) > 2 and re.fullmatch(r"\s*\d{4}\s*", parts[1]) else re.sub(r"[\d().,]+", " ", r[who.end():])
    return f"{norm_text(who[1])}|{y[0]}|{norm_text(src)[:40]}"


def _extras_wos(text):
    out, cur, tag = [], defaultdict(list), None
    for line in text.splitlines():
        if line[:2] == "ER":
            out.append(cur)
            cur, tag = defaultdict(list), None
        elif line[:3].strip():
            tag = line[:2]
            cur[tag].append(line[3:].strip())
        elif tag and line.strip():
            cur[tag].append(line.strip())
    return [{"cited_by": next((int(x) for x in c["TC"] if x.isdigit()), None), "affiliations": [re.sub(r"^\[.*?\]\s*", "", x) for x in c["C1"]], "references": c["CR"], "keywords_plus": [k.strip() for k in " ".join(c["ID"]).split(";") if k.strip()]} for c in out if c.get("TI")]


def load(files: list, thesaurus=None) -> dict:
    """Read and join exports (Web of Science, Scopus CSV, RIS, BibTeX, PubMed, JSON from search or fetch) and remove certain duplicates."""
    from .documents import read_text
    from .litreview import dedupe
    from .sysreview import parse_records

    recs, src, notes = [], [], []
    for f in files:
        p = check_path(f)
        if p.suffix.lower() == ".json":
            d = read_json(p)
            d = d.get("results") or d.get("records") or d.get("papers") if isinstance(d, dict) else d
            if not isinstance(d, list) or not all(isinstance(r, dict) for r in d):
                raise PhdriError("invalid_input", f"'{p.name}' holds no list of records.")
            got = [{**r, "journal": r.get("journal") or r.get("container"), "authors": [a if isinstance(a, str) else ", ".join(filter(None, [a.get("family"), a.get("given")])) for a in r.get("authors") or []], "keywords": r.get("keywords") if isinstance(r.get("keywords"), list) else [k.strip() for k in str(r.get("keywords") or "").split(";") if k.strip()]} for r in d]
        else:
            got, n = parse_records(p)
            notes += n
            text = read_text(p)
            extra = []
            if p.suffix.lower() in (".txt", ".ciw") and re.match(r"\s*(?:FN|PT) \S", text):
                extra = _extras_wos(text)
            elif p.suffix.lower() == ".ris" or re.search(r"(?m)^TY  ?-", text[:3000]):  # Scopus and Lens put the count into a note
                extra = [{"cited_by": int(m[1]) if (m := re.search(r"(?i)^N1  ?-.*?cited by[^\S\n]*:[^\S\n]*(\d+)", one, re.M)) else None, "affiliations": [x.strip() for x in re.findall(r"(?m)^AD  ?- *(.+)", one)]}
                         for one in re.split(r"(?m)^(?=TY  ?-)", text)[1:]]
            elif p.suffix.lower() in (".csv", ".tsv"):
                pick = lambda r, *k: next((r[x] for x in r if x and x.strip().lower() in k and r[x]), "")
                extra = [{"cited_by": int(v) if (v := pick(r, "cited by", "times cited, all databases", "times cited, wos core").strip()).isdigit() else None, "affiliations": [x.strip() for x in pick(r, "affiliations", "addresses").split(";") if x.strip()], "references": [x.strip() for x in pick(r, "references", "cited references").split(";") if x.strip()]}
                         for r in csv.DictReader(io.StringIO(text), delimiter="\t" if p.suffix.lower() == ".tsv" else ",")]
            if extra and len(extra) == len(got):
                got = [{**r, **{k: v for k, v in e.items() if v not in (None, [])}} for r, e in zip(got, extra)]
            elif extra:
                notes.append(f"'{p.name}': citations and addresses could not be matched to the records, so they were left out.")
        src.append({"file": p.name, "records": len(got)})
        recs += got
    d = dedupe(recs)
    same = {}
    if thesaurus:
        t = read_json(thesaurus)
        if not isinstance(t, dict):
            raise PhdriError("invalid_input", "The word list is an object: {\"variant\": \"preferred term\"}. An empty preferred term removes the word.")
        same = {norm_text(k): v for k, v in t.items()}
    for r in d["unique"]:
        ks = []
        for k in r.get("keywords") or []:
            n = norm_text(re.sub(r"\*|/.*$", "", str(k)))
            v = same.get(n, n)
            if v:
                ks.append(norm_text(v))
        r["terms"] = sorted(set(ks))
        r["countries"] = sorted(set(r.get("countries") or []) | {c for a in r.get("affiliations") or [] if (c := _country(a))})
        r["refs"] = sorted({k for x in r.get("references") or [] if (k := _refkey(str(x)))})
        r["year"] = int(m[0]) if (m := re.search(r"\d{4}", str(r.get("year") or ""))) else None
    return {"records": d["unique"], "sources": src, "duplicates_removed": d["removed_count"], "possible_duplicates": len(d["possible_duplicates"]), "notes": notes}


def _name(a: str) -> str:
    """Surname and first initial: the usual, imperfect key for an author."""
    p = [x.strip() for x in str(a).split(",")]
    if len(p) == 1:
        w = p[0].split()
        p = [w[0], w[1]] if len(w) == 2 and re.fullmatch(r"[A-Z]{1,3}\.?", w[1]) else [" ".join(w[1:]) or w[0], w[0] if len(w) > 1 else ""]
    return f"{p[0].title() if p[0].isupper() else p[0]}, {p[1][:1].upper()}" if len(p) > 1 and p[1] else p[0]


def h_index(c: list[int]) -> int:
    return sum(x >= i for i, x in enumerate(sorted(c, reverse=True), 1))


def g_index(c: list[int]) -> int:
    g, s = 0, 0
    for i, x in enumerate(sorted(c, reverse=True), 1):
        s += x
        if s >= i * i:
            g = i
    return g


def _have(R, k):
    return {"with": sum(bool(r.get(k)) or r.get(k) == 0 for r in R), "of": len(R)}


def overview(data: dict, today=None, top=15) -> dict:
    """Growth, authors, journals, countries and most cited records, with how complete each field is."""
    from .sources import today as _today

    R, yr = data["records"], Counter()
    if not R:
        raise PhdriError("empty_file", "There are no records.")
    yr.update(r["year"] for r in R if r["year"])
    this = _today(today).year
    full = {y: n for y, n in yr.items() if y < this}
    rate = drop = None
    if len(full) >= 4:
        last, before = max(full), sorted(full)[-2]
        fit = dict(full)
        if full[last] < full[before] / 2:
            drop = f"{last} has {fit.pop(last)} records against {full[before]} in {before}. If the search was run during or soon after {last}, that year is incomplete. It was left out of the growth rate."
        xs, ys = list(fit), [math.log(n) for n in fit.values()]
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        rate = math.exp(sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)) - 1
    au, cit, jr, jc, co, mcp = Counter(), defaultdict(list), Counter(), defaultdict(list), Counter(), Counter()
    first = {}
    for r in R:
        names = list(dict.fromkeys(map(_name, r.get("authors") or [])))
        for a in names:
            au[a] += 1
            first[a] = min(first.get(a, 9999), r["year"] or 9999)
            if r.get("cited_by") is not None:
                cit[a].append(r["cited_by"])
        if r.get("journal"):
            j = norm_text(r["journal"])
            jr[j] += 1
            jc[j].append(r["journal"])
        co.update(r["countries"])
        if len(r["countries"]) > 1:
            mcp.update(r["countries"])
    n_au = [len(r["authors"]) for r in R if r.get("authors")]
    has_c = _have(R, "cited_by")
    ranked = sorted((r for r in R if r.get("cited_by") is not None), key=lambda r: -r["cited_by"])
    per = lambda r: r["cited_by"] / max(1, this - r["year"] + 1) if r["year"] else None
    return clean({"sources": data["sources"], "records": len(R), "duplicates_removed": data["duplicates_removed"], "possible_duplicates": data["possible_duplicates"], "years": [min(yr), max(yr)] if yr else None, "per_year": dict(sorted(yr.items())), "current_year_incomplete": this in yr,
                  "yearly_growth": rate, "growth_basis": "Exponential trend fitted to the years with records, before the current year." if rate is not None else None, "last_year_warning": drop,
                  "field_completeness": {k: _have(R, k) for k in ("year", "authors", "journal", "doi", "terms", "countries", "cited_by", "refs")},
                  "authors": {"different": len(au), "per_record": sum(n_au) / len(n_au) if n_au else None, "single_author_records": sum(x == 1 for x in n_au), "most_records": [{"author": a, "records": n, **({"h_in_set": h_index(cit[a]), "g_in_set": g_index(cit[a])} if cit[a] else {})} for a, n in au.most_common(top)]},
                  "journals": {"different": len(jr), "most_records": [{"journal": jc[j][0], "records": n} for j, n in jr.most_common(top)]},
                  "countries": [{"country": c, "records": n, "with_other_countries": mcp[c]} for c, n in co.most_common(top)], "international_share": sum(len(r["countries"]) > 1 for r in R) / k if (k := sum(bool(r["countries"]) for r in R)) else None,
                  "most_cited": [{"title": r["title"], "year": r["year"], "cited_by": r["cited_by"], "per_year": per(r), "doi": r.get("doi")} for r in ranked[:top]] if has_c["with"] else None, "notes": data["notes"],
                  "note": "Authors are joined by surname and first initial, so common names merge different people and one person can appear twice. h and g count this set only. Countries come from addresses. " + NOTE})


def laws(data: dict) -> dict:
    """Lotka's law for author productivity and Bradford's zones for journals."""
    np, R = need("numpy"), data["records"]
    from scipy.optimize import minimize_scalar
    from scipy.special import zeta

    per = Counter(a for r in R for a in set(map(_name, r.get("authors") or [])))
    lot = None
    if len(per) >= 30:
        x = np.array(list(per.values()), float)
        f = minimize_scalar(lambda b: b * np.log(x).sum() + len(x) * math.log(zeta(b)), bounds=(1.05, 8), method="bounded")
        b = float(f.x)
        ks = max(abs(float((x <= k).mean()) - float(sum(j ** -b for j in range(1, k + 1)) / zeta(b))) for k in range(1, int(x.max()) + 1))
        lot = {"authors": len(x), "exponent": b, "largest_difference": ks, "critical_1_percent": 1.63 / math.sqrt(len(x)), "fits": ks < 1.63 / math.sqrt(len(x)), "observed": {int(k): int((x == k).sum()) for k in sorted(set(x))}, "expected": {int(k): len(x) * k ** -b / float(zeta(b)) for k in sorted(set(x))}, "note": "Lotka's classic value is 2. The limit is approximate, because the exponent was estimated from the same data."}
    js = Counter(norm_text(r["journal"]) for r in R if r.get("journal"))
    lab = {norm_text(r["journal"]): r["journal"] for r in R if r.get("journal")}
    brad = None
    if sum(js.values()) >= 30 and len(js) >= 3:
        total, cum, zones = sum(js.values()), 0, [[], [], []]
        for j, n in js.most_common():
            zones[min(2, int(3 * cum / total))].append((j, n))
            cum += n
        k = [len(z) for z in zones]
        brad = {"records": total, "journals": len(js), "zones": [{"zone": i, "journals": len(z), "records": sum(n for _, n in z)} for i, z in enumerate(zones, 1)], "core": [{"journal": lab[j], "records": n} for j, n in zones[0][:30]], "multipliers": [k[1] / k[0], k[2] / k[1]] if all(k) else None, "note": "Under Bradford's law the two multipliers are similar. The core lists where this set was published, not the best journals."}
    if not lot and not brad:
        raise PhdriError("too_few_cases", "At least 30 authors, or 30 records in journals, are needed.")
    return clean({"lotka": lot, "bradford": brad, "note": NOTE})


# ---- networks

KINDS = {"terms": "Keywords used in the same record", "authors": "Authors who wrote together", "countries": "Countries on the same record", "references": "Works cited together (co-citation)", "coupling": "Records that cite the same works"}


def network(data: dict, kind="terms", least=2, top=100, seed=0, out=None) -> dict:
    """A weighted network with groups. Strength is association strength: observed links over those expected by chance."""
    nx, R = need("networkx"), data["records"]
    if kind not in KINDS:
        raise PhdriError("invalid_input", f"Unknown network '{kind}'.", "Use: " + ", ".join(KINDS))
    label, occ, W, skipped = {}, Counter(), Counter(), 0
    if kind == "coupling":
        key = lambda i, r: r.get("doi") or f"r{i}"
        sets = {key(i, r): set(r["refs"]) for i, r in enumerate(R) if r["refs"]}
        label = {key(i, r): f"{(_name(r['authors'][0]) if r.get('authors') else 'n.a.')} ({r['year'] or 'n.d.'}) {(r['title'] or '')[:60]}" for i, r in enumerate(R)}
        occ.update({k: len(v) for k, v in sets.items()})
        where = defaultdict(list)
        for k, v in sets.items():
            for x in v:
                where[x].append(k)
        for v in where.values():
            if len(v) <= 300:
                W.update(itertools.combinations(sorted(v), 2))
            else:
                skipped += 1
        keep = {k for k, _ in occ.most_common(top)}
    else:
        get = {"terms": lambda r: r["terms"], "authors": lambda r: sorted(set(map(_name, r.get("authors") or []))), "countries": lambda r: r["countries"], "references": lambda r: r["refs"]}[kind]
        lists = [get(r) for r in R]
        occ.update(x for v in lists for x in v)
        keep = {k for k, n in sorted(occ.items(), key=lambda x: (-x[1], x[0])) if n >= least}
        keep = set(sorted(keep, key=lambda k: (-occ[k], k))[:top])
        for v in lists:
            v = [x for x in v if x in keep]
            if len(v) > 100 and kind == "authors":
                skipped += 1
                continue
            W.update(itertools.combinations(sorted(v), 2))
    G = nx.Graph()
    G.add_nodes_from(keep)
    m2 = 2 * sum(W.values()) or 1
    deg = Counter()
    for (a, b), n in W.items():
        deg[a] += n
        deg[b] += n
    for (a, b), n in W.items():
        if a in keep and b in keep and (kind != "coupling" or n >= least):
            G.add_edge(a, b, weight=n, strength=m2 * n / (deg[a] * deg[b]))
    if G.number_of_edges() < 1:
        raise PhdriError("too_small", f"No links were found between {kind}.", {"references": "Cited references are needed: export full records with cited references.", "coupling": "Cited references are needed: export full records with cited references.", "countries": "Addresses are needed in the export."}.get(kind, "Lower --least, or collect more records."))
    H = G.subgraph([n for n in G if G.degree(n)])
    groups = sorted(nx.community.louvain_communities(H, weight="strength", seed=seed), key=lambda c: (-len(c), min(c)))
    q = nx.community.modularity(H, groups, weight="strength")
    name = lambda k: label.get(k, k)
    rows = []
    for i, c in enumerate(groups, 1):
        inside, outside = [d["weight"] for a, b, d in H.subgraph(c).edges(data=True)], sum(H[a][b]["weight"] for a in c for b in H[a] if b not in c)
        eq = lambda a, b: H[a][b]["weight"] ** 2 / (occ[a] * occ[b])
        rows.append({"group": i, "size": len(c), "members": [name(k) for k in sorted(c, key=lambda k: (-occ[k], k))[:12]], "links_inside": sum(inside), "links_outside": outside, "density": 100 * sum(eq(a, b) for a, b in H.subgraph(c).edges()) / len(c) if kind == "terms" else None, "centrality": 10 * sum(eq(a, b) for a in c for b in H[a] if b not in c) if kind == "terms" else None})
    if kind == "terms" and len(rows) >= 4:
        med = lambda k: sorted(r[k] for r in rows)[len(rows) // 2]
        mc, md = med("centrality"), med("density")
        for r in rows:
            hi, de = r["centrality"] >= mc, r["density"] >= md
            r["position"] = "central and developed" if hi and de else "central, less developed" if hi else "developed, apart" if de else "marginal: new or fading"
    links = sorted(H.edges(data=True), key=lambda e: (-e[2]["weight"], e[0], e[1]))
    res = {"kind": kind, "means": KINDS[kind], "records": len(R), "items_found": len(occ), "items_shown": H.number_of_nodes(), "links": H.number_of_edges(), "least": least, "seed": seed, "modularity": q, "groups": rows, "strongest": [{"a": name(a), "b": name(b), "together": d["weight"], "strength": d["strength"]} for a, b, d in links[:25]], "most_frequent": [{"item": name(k), "count": n} for k, n in occ.most_common(25)], "left_out": skipped,
           "note": "Groups come from an algorithm and change with the limits, the seed and the search. Name them only after reading records from each. " + ("The grouping is weak (modularity below 0.3). " if q < .3 else "") + NOTE}
    if kind == "terms":
        from .common import similarity

        ks = [k for k, n in occ.most_common(400) if n >= max(1, least // 2)]
        flat = lambda s: s.replace(" ", "").rstrip("s")
        res["possible_variants"] = [[a, b, occ[a], occ[b]] for a, b in itertools.combinations(ks, 2) if len(a) > 4 and (flat(a) == flat(b) or (abs(len(a) - len(b)) < 3 and a[0] == b[0] and similarity(a, b) >= .93))][:30]
    if out:
        res["files"] = _export(H, occ, {k: i for i, c in enumerate(groups, 1) for k in c}, name, out)
    return clean(res)


def _export(H, occ, grp, name, out) -> list[str]:
    """VOSviewer (.txt map and network), GEXF for Gephi, or CSV."""
    p = check_path(out, must_exist=False)
    ids = {k: i for i, k in enumerate(sorted(H), 1)}
    tidy = lambda s: re.sub(r"[\t\r\n\"]+", " ", str(s))
    if p.suffix.lower() == ".txt":
        net = p.with_name(p.stem + "-network.txt")
        write_atomic(p, "id\tlabel\tcluster\tweight<Occurrences>\n" + "".join(f"{i}\t{tidy(name(k))}\t{grp[k]}\t{occ[k]}\n" for k, i in ids.items()))
        write_atomic(net, "".join(f"{ids[a]}\t{ids[b]}\t{d['weight']}\n" for a, b, d in H.edges(data=True)))
        return [str(p), str(net)]
    if p.suffix.lower() == ".csv":
        e = p.with_name(p.stem + "-links.csv")
        return [str(write_table([{"id": i, "label": name(k), "group": grp[k], "count": occ[k]} for k, i in ids.items()], p)), str(write_table([{"a": ids[a], "b": ids[b], "together": d["weight"], "strength": round(d["strength"], 4)} for a, b, d in H.edges(data=True)], e))]
    if p.suffix.lower() == ".gexf":
        nx = need("networkx")
        xml = lambda s: re.sub(r"[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", "", str(s))
        G = nx.Graph()
        for k, i in ids.items():
            G.add_node(i, label=xml(name(k)), group=grp[k], count=occ[k])
        G.add_weighted_edges_from((ids[a], ids[b], d["weight"]) for a, b, d in H.edges(data=True))
        return [str(write_atomic(p, "\n".join(nx.generate_gexf(G)) + "\n"))]
    raise PhdriError("bad_format", f"Cannot write '{p.suffix}'.", "Use .txt for VOSviewer, .gexf for Gephi, or .csv.")


def evolution(data: dict, cuts: list[int], least=2, top=60, seed=0) -> dict:
    """How groups of terms continue from one period to the next."""
    R = [r for r in data["records"] if r["year"]]
    if not cuts or cuts != sorted(set(cuts)):
        raise PhdriError("invalid_input", "Give the last year of each period but the final one, in order, such as 2014,2019.")
    edges = [-10 ** 6, *cuts, 10 ** 6]
    P = [[r for r in R if a < r["year"] <= b] for a, b in zip(edges, edges[1:])]
    if any(len(p) < 10 for p in P):
        raise PhdriError("too_few_cases", f"Each period needs at least 10 records. Found: {[len(p) for p in P]}")
    out, flows = [], []
    for p in P:
        n = network({**data, "records": p}, "terms", least, top, seed)
        out.append({"years": [min(r["year"] for r in p), max(r["year"] for r in p)], "records": len(p), "groups": [{"name": g["members"][0], "members": g["members"], "position": g.get("position")} for g in n["groups"][:12]]})
    for i, (a, b) in enumerate(zip(out, out[1:])):
        for g in a["groups"]:
            for h in b["groups"]:
                s = set(g["members"]) & set(h["members"])
                if s:
                    flows.append({"from_period": i + 1, "from": g["name"], "to": h["name"], "shared": sorted(s), "inclusion": len(s) / min(len(g["members"]), len(h["members"]))})
    A, B = Counter(t for r in P[0] for t in r["terms"]), Counter(t for r in P[-1] for t in r["terms"])
    ch = sorted(((B[t] / len(P[-1]) - A[t] / len(P[0]), t) for t in {*A, *B} if A[t] + B[t] >= 5), reverse=True)
    return clean({"periods": out, "continues": sorted(flows, key=lambda f: (f["from_period"], -f["inclusion"])), "rising_terms": [{"term": t, "change_in_share": d, "first": A[t], "last": B[t]} for d, t in ch[:10] if d > 0], "falling_terms": [{"term": t, "change_in_share": d, "first": A[t], "last": B[t]} for d, t in ch[::-1][:10] if d < 0], "note": "Inclusion is the shared terms over the smaller group, using the 12 most frequent terms of each. New keywords can be a new name for an old idea. " + NOTE})


def fetch(query: str, out, limit=200, from_year=None, to_year=None) -> dict:
    """Collect records with references, countries and citations from OpenAlex. Only the query is sent."""
    from integrations import http, openalex

    if not 1 <= limit <= 5000:
        raise PhdriError("invalid_input", "limit runs from 1 to 5000.")
    f = ",".join(filter(None, [f"from_publication_date:{from_year}-01-01" if from_year else None, f"to_publication_date:{to_year}-12-31" if to_year else None]))
    got, cur, total = [], "*", None
    while cur and len(got) < limit:
        d = http.get_json(f"{openalex.BASE}/works", {"search": query, "filter": f or None, "per_page": min(100, limit - len(got)), "cursor": cur}, openalex._headers(), service="OpenAlex")
        total = (d.get("meta") or {}).get("count")
        for w in d.get("results") or []:
            au = w.get("authorships") or []
            got.append({**openalex.to_paper(w), "references": w.get("referenced_works") or [], "countries": sorted({c for a in au for c in a.get("countries") or []}), "affiliations_named": sorted({i.get("display_name") for a in au for i in a.get("institutions") or [] if i.get("display_name")}), "keywords": [k.get("display_name") for k in w.get("keywords") or [] if k.get("display_name")]})
        cur = (d.get("meta") or {}).get("next_cursor") if d.get("results") else None
    log = {"database": "OpenAlex", "query": query, "filter": f, "date": now()[:10], "hits": total, "collected": len(got)}
    write_atomic(out, json.dumps(clean({"search": log, "records": got}), ensure_ascii=False))
    return {"file": str(check_path(out)), "search": log, "note": ("Only part of the hits was collected, in order of relevance, so counts by year and country describe that part. " if total and total > len(got) else "") + "Keywords are assigned by OpenAlex and not by the authors. Countries are two-letter codes."}
