"""Replay a published review: Cheng et al. (2019), forests and poverty alleviation, doi:10.1186/s13750-019-0148-4.

The search exports and the lists of articles kept at each stage come from the CiteSource project (github.com/ESHackathon/CiteSource).
They are downloaded for the check and are not part of this repository.

    python scripts/review_replay.py            download and run
    python scripts/review_replay.py --dir DIR  use a folder that already holds the .ris files
"""
import argparse
import csv
import io
import json
import sys
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from phdri import litreview, sysreview as S  # noqa: E402
from phdri.common import norm_text, similarity  # noqa: E402

URL = "https://codeload.github.com/ESHackathon/CiteSource/tar.gz/refs/heads/main"
SEARCHES = ["AGRIS", "CAB", "EconLit", "GreenFile", "McK", "RM", "WoS_early", "WoS_later"]
PUBLISHED = {"unique_records": 5619, "included": 242}
WHO = "Published decisions"


def fetch(to: Path) -> Path:
    with urllib.request.urlopen(URL, timeout=300) as r:
        data = r.read()
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        for m in t.getmembers():
            if m.isfile() and "/working_example_data/" in m.name and m.name.endswith(".ris"):
                (to / Path(m.name).name).write_bytes(t.extractfile(m).read())
    return to


def finder(records: dict):
    titles, dois, words = {}, {}, {}
    for i, r in records.items():
        t = norm_text(r.get("title") or "")
        titles.setdefault(t, i)
        if r.get("doi"):
            dois.setdefault(r["doi"], []).append(i)
        for w in set(t.split()):
            if len(w) > 5:
                words.setdefault(w, set()).add(i)

    def find(r):
        t = norm_text(r.get("title") or "")
        if t in titles:
            return titles[t]
        for i in dois.get(r.get("doi") or "-", []):
            if litreview._same_work(r, records[i]):
                return i
        near = {}
        for w in {w for w in t.split() if len(w) > 5}:
            for i in words.get(w, ()):
                near[i] = near.get(i, 0) + 1
        best = max(((similarity(r["title"], records[i]["title"]), i) for i in sorted(near, key=near.get, reverse=True)[:40]), default=(0, None))
        return best[1] if best[0] >= .88 else None

    return find


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir")
    a = ap.parse_args()
    began = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        src = Path(a.dir) if a.dir else fetch(tmp)
        rev, out = tmp / "review", {}
        S.init(rev, {"title": "Replay", "question": "What is the evidence on forests and poverty alleviation?", "reviewers": [WHO], "screeners": 1,
                     "criteria": [{"id": "E1", "kind": "exclude", "text": "Not kept by the published review"}]})
        for n in SEARCHES:
            r = S.import_records(rev, src / f"{n}.ris", n, "see the published review", "2017-03-03", WHO)
            out.setdefault("imported", {})[n] = r.get("imported", r.get("records"))
        d = S.dedupe(rev, WHO)
        out.update(removed_as_certain=len(d["removed"]), left_for_a_person=len(d["possible"]), unique_records=d["remaining"], unique_records_published=PUBLISHED["unique_records"])
        lists = {k: S.parse_records(src / f"{k}.ris")[0] for k in ("TiAb", "Final")}
        s = S._open(rev)[1]
        find = finder({i: s.records[i] for i in s.active()})
        # articles that the authors kept but that are in none of the search files came from other sources
        extra, seen = [], set()
        for r in lists["Final"] + lists["TiAb"]:
            if find(r) is None and norm_text(r["title"]) not in seen:
                seen.add(norm_text(r["title"]))
                extra.append(r)
        out["kept_by_authors_but_not_in_search_files"] = {"final": sum(find(r) is None for r in lists["Final"]), "title_abstract": sum(find(r) is None for r in lists["TiAb"])}
        (tmp / "extra.ris").write_text("".join(f"TY  - JOUR\nTI  - {r['title']}\nPY  - {r.get('year') or ''}\nER  - \n" for r in extra), encoding="utf-8")
        S.import_records(rev, tmp / "extra.ris", "Other sources", "not applicable", "2017-03-03", WHO, other_source=True)
        s = S._open(rev)[1]
        act = {i: s.records[i] for i in s.active()}
        find = finder(act)
        final = {find(r) for r in lists["Final"]} - {None}
        kept = {find(r) for r in lists["TiAb"]} - {None} | final

        def sheet(stage, ids, yes):
            p = tmp / f"{stage}.csv"
            with open(p, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["id", "decision", "criterion"])
                w.writerows([i, "include" if i in yes else "exclude", "" if i in yes else "E1"] for i in ids)
            return S.screen(rev, WHO, stage, sheet=p)

        sheet("title_abstract", act, kept)
        ev, _ = S._open(rev)
        S._write(rev, ev, [(WHO, "fulltext", {"record": i, "status": "retrieved"}) for i in sorted(kept)])
        sheet("fulltext", sorted(kept), final)
        p = S.prisma(rev, tmp / "flow.json")
        out.update(flow=p["counts"], flow_complete=p["complete"], flow_adds_up=(p["check"] or {}).get("consistent", (p["check"] or {}).get("passed")), final_list=len(lists["Final"]), included=p["counts"]["included_studies"],
                   included_published=PUBLISHED["included"], history_intact=S.status(rev)["history_intact"], seconds=round(time.time() - began, 1))
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0 if out["included"] == PUBLISHED["included"] and p["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
