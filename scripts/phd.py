#!/usr/bin/env python3
"""Command line for PhD Research Intelligence. Every command prints one JSON object."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from phdri import __version__  # noqa: E402
from phdri.common import PhdriError, clean, read_json, write_atomic  # noqa: E402


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise PhdriError("usage", message, f"Run: {self.prog} --help")


def no_constant(word):
    raise ValueError(f"{word} is not a JSON number")


def js(text, name):
    """JSON given inline, or as @file."""
    if text.startswith("@"):
        return read_json(text[1:])
    try:
        return json.loads(text, parse_constant=no_constant)
    except ValueError as exc:
        raise PhdriError("bad_json", f"{name} is not valid JSON: {exc}", "On Windows, put the JSON in a file and pass @file.json.") from exc


def obj(path):
    data = read_json(path)
    if not isinstance(data, dict):
        raise PhdriError("invalid_input", "Expected a JSON object in curly brackets.", "See core/using-the-tools.md for the shape of each input file.")
    return data


def records(path):
    data = read_json(path)
    if isinstance(data, dict):
        data = data.get("records") or data.get("results") or data.get("unique")
    if not isinstance(data, list):
        raise PhdriError("invalid_input", "Expected a JSON list, or an object with 'records'.")
    if any(not isinstance(r, dict) for r in data):
        raise PhdriError("invalid_input", "Every record must be a JSON object.")
    return data


def doc_extract(a):
    from phdri.documents import load

    d = load(a.file, ocr=a.ocr, lang=a.lang, tables=a.tables)
    if a.max_chars is not None:
        left = a.max_chars
        for pg in d["pages"]:
            if len(pg["text"]) > left:
                pg["text"], pg["truncated"] = pg["text"][:left], True
            left -= len(pg["text"])
        if any(p.get("truncated") for p in d["pages"]):
            d["warnings"].append(f"Text was cut at {a.max_chars} characters. Later pages were not returned in full.")
    return d


def paper_batch(a):
    from phdri import papers
    from phdri.common import write_table

    r = papers.batch(a.dir)
    if a.matrix and r["records"]:
        r["matrix_file"] = str(write_table(papers.matrix_rows(r["records"]), a.matrix))
    return r


def paper_compare(a):
    from phdri import papers
    from phdri.common import write_table

    r = papers.compare(a.files)
    if a.matrix:
        r["matrix_file"] = str(write_table(r["matrix"], a.matrix))
    return r


def lit_dedupe(a):
    from phdri.litreview import dedupe

    r = dedupe(records(a.file))
    if a.out:
        r["file"] = str(write_atomic(a.out, json.dumps(clean(r.pop("unique")), indent=2, ensure_ascii=False)))
    return r


def refs(path):
    from phdri.citations import load_references

    return load_references(path)


def cite_check(a):
    from phdri.citations import check_citations
    from phdri.documents import full_text, load

    return check_citations(full_text(load(a.doc)), refs(a.refs))


def stats_notebook(a):
    from integrations.jupyter import write_notebook

    return write_notebook(a.data, [{"test": a.test, "params": js(a.params, "--params")}], a.out)


def stats_model(a):
    from phdri import models

    p = js(a.params, "--params")
    if not isinstance(p, dict):
        raise PhdriError("invalid_input", "--params must be a JSON object.")
    r = models.run(a.model, p, path=a.data, sheet=a.sheet, alpha=a.alpha)
    if a.r_check:
        from integrations import rbridge

        try:
            r["r_check"] = rbridge.run_code(models.r_code(a.model, p, "PHDRI_DATA"), a.data)
        except PhdriError as exc:  # the main result still stands
            r["r_check"] = {"ok": False, "error": exc.as_dict()}
    return r


def call(module, fn):
    """Look up a function only when its command runs, so that optional packages stay optional."""
    import importlib

    return getattr(importlib.import_module(module), fn)


def artifacts(items):
    out = {}
    for i in items or []:
        name, sep, path = i.partition("=")
        if not sep or not path:
            raise PhdriError("invalid_input", f"'{i}' should look like name=path.")
        out[name] = path
    return out


def build_parser() -> Parser:
    p = Parser(prog="phd.py", description=__doc__)
    p.add_argument("--version", action="version", version=__version__)
    top = p.add_subparsers(dest="group", required=True, metavar="GROUP")

    def group(name, text):
        return top.add_parser(name, help=text, description=text).add_subparsers(dest="command", required=True, metavar="COMMAND")

    def cmd(g, name, text, fn, *args):
        c = g.add_parser(name, help=text, description=text)
        for flags, kw in args:
            c.add_argument(*flags, **kw)
        c.set_defaults(fn=fn)

    A = lambda *f, **k: (f, k)
    role = A("--role", required=True, choices=["student", "supervisor"])

    g = group("doc", "Read documents")
    cmd(g, "extract", "Extract text", doc_extract, A("file"), A("--ocr", default="auto", choices=["auto", "always", "never"]), A("--lang", default="eng"), A("--tables", action="store_true"), A("--max-chars", type=int))
    cmd(g, "figures", "Save figures from a PDF", lambda a: call("phdri.documents", "extract_figures")(a.file, a.out), A("file"), A("--out", required=True))

    g = group("paper", "Analyse research papers")
    cmd(g, "analyse", "Draft a record of one paper", lambda a: call("phdri.papers", "analyse")(a.file), A("file"))
    cmd(g, "batch", "Analyse every paper in a folder", paper_batch, A("dir"), A("--matrix"))
    cmd(g, "compare", "Compare papers", paper_compare, A("files", nargs="+"), A("--matrix"))

    g = group("lit", "Literature review")
    L = lambda fn, load=obj: (lambda a: call("phdri.litreview", fn)(load(a.file)))
    cmd(g, "strategy", "Build search strings", L("search_strategy"), A("file"))
    cmd(g, "dedupe", "Remove duplicate records", lit_dedupe, A("file"), A("--out"))
    cmd(g, "prisma", "Check flow counts", L("prisma"), A("file"))
    cmd(g, "matrix", "Write a literature matrix", lambda a: call("phdri.litreview", "write_matrix")(records(a.file), a.out), A("file"), A("--out", required=True))
    cmd(g, "gaps", "Grade candidate gaps", L("gaps"), A("file"))
    cmd(g, "kappa", "Screening agreement", L("kappa"), A("file"))

    g = group("search", "Search open bibliographic services")
    cmd(g, "papers", "Search for papers", lambda a: call("integrations.search", "search_papers")(a.query, source=a.source, limit=a.limit, from_year=a.from_year),
        A("query"), A("--source"), A("--limit", type=int, default=10), A("--from-year", type=int))

    g = group("cite", "Citations and references")
    cmd(g, "doi", "Verify one DOI", lambda a: call("phdri.citations", "verify_doi")(a.doi, title=a.title, year=a.year, author=a.author), A("doi"), A("--title"), A("--year", type=int), A("--author"))
    cmd(g, "verify", "Verify a reference list", lambda a: call("phdri.citations", "verify_references")(refs(a.refs)), A("refs"))
    cmd(g, "format", "Format a bibliography", lambda a: call("phdri.citations", "format_bibliography")(refs(a.refs), a.style), A("refs"), A("--style", required=True))
    cmd(g, "check", "Match citations to references", cite_check, A("doc"), A("--refs", required=True))
    cmd(g, "dupes", "Find duplicate references", lambda a: call("phdri.citations", "find_duplicates")(refs(a.refs)), A("refs"))

    g = group("data", "Datasets")
    cmd(g, "profile", "Profile a dataset", lambda a: call("phdri.datasets", "profile")(a.file, sheet=a.sheet), A("file"), A("--sheet", help="sheet of a workbook, or table of a database"))
    cmd(g, "missing", "Describe missing data", lambda a: call("phdri.datasets", "missing")(a.file, sheet=a.sheet), A("file"), A("--sheet"))
    cmd(g, "clean", "Apply logged cleaning steps", lambda a: call("phdri.datasets", "clean_data")(a.file, read_json(a.ops), a.out), A("file"), A("--ops", required=True), A("--out", required=True))

    g = group("stats", "Statistics")
    cmd(g, "run", "Run a test", lambda a: call("phdri.stats", "run")(a.test, js(a.params, "--params"), path=a.data, sheet=a.sheet, alpha=a.alpha),
        A("--data", required=True), A("--test", required=True), A("--params", required=True), A("--alpha", type=float, default=.05), A("--sheet"))
    cmd(g, "reported", "Recalculate the statistics written in a manuscript", lambda a: call("phdri.reported", "check")(a.file, a.alpha), A("file"), A("--alpha", type=float, default=.05))
    cmd(g, "power", "Plan a sample size", lambda a: call("phdri.stats", "power")(a.design, effect=a.effect, alpha=a.alpha, power=a.power, groups=a.groups, margin=a.margin, proportion=a.proportion, population=a.population, extra=js(a.extra, "--extra") if a.extra else None),
        A("--design", required=True), A("--effect", type=float), A("--alpha", type=float, default=.05), A("--power", type=float, default=.8), A("--groups", type=int, default=2), A("--margin", type=float), A("--proportion", type=float, default=.5), A("--population", type=int), A("--extra", metavar="JSON", help="settings for regression, chi_square, two_proportions, survival and cluster"))
    cmd(g, "model", "Fit an advanced model", stats_model, A("--data", required=True), A("--model", required=True), A("--params", required=True), A("--alpha", type=float, default=.05), A("--sheet"), A("--r-check", action="store_true", help="also run the R version, if R is installed"))
    cmd(g, "model-list", "List the advanced models and their parameters", lambda a: call("phdri.models", "MODELS"))
    cmd(g, "model-code", "Write R code for an advanced model", lambda a: {"r": call("phdri.models", "r_code")(a.model, js(a.params, "--params"), a.data)}, A("--model", required=True), A("--params", required=True), A("--data", default="data.csv"))
    cmd(g, "code", "Write Python, R and SPSS code", lambda a: call("phdri.stats", "equivalent_code")(a.test, js(a.params, "--params"), a.data), A("--test", required=True), A("--params", required=True), A("--data", default="data.csv"))
    cmd(g, "verify-r", "Repeat a test in R, if R is installed", lambda a: call("integrations.rbridge", "run")(a.test, js(a.params, "--params"), a.data), A("--data", required=True), A("--test", required=True), A("--params", required=True))
    cmd(g, "notebook", "Write a Jupyter notebook that repeats a test", stats_notebook, A("--data", required=True), A("--test", required=True), A("--params", required=True), A("--out", required=True))
    cmd(g, "ml", "Evaluate saved predictions", lambda a: call("phdri.stats", "ml_evaluate")(a.file, y_true=a.y_true, y_pred=a.y_pred, y_pred_b=a.y_pred_b, task=a.task, seed=a.seed),
        A("file"), A("--y-true", required=True), A("--y-pred", required=True), A("--y-pred-b"), A("--task", default="classification", choices=["classification", "regression"]), A("--seed", type=int, default=0))

    g = group("viz", "Figures")
    cmd(g, "render", "Render a figure and its script", lambda a: call("phdri.viz", "render_file")(a.spec, a.out), A("spec"), A("--out", required=True))

    g = group("thesis", "Thesis checks")
    cmd(g, "check", "Check consistency", lambda a: call("phdri.thesis", "check")(a.files, template=a.template, refs=a.refs), A("files", nargs="+"), A("--template"), A("--refs"))

    g = group("journal", "Journals")
    cmd(g, "match", "Compare an abstract with journal scopes", lambda a: call("phdri.journals", "match")(call("phdri.documents", "full_text")(call("phdri.documents", "load")(a.abstract)), read_json(a.journals)), A("--abstract", required=True), A("--journals", required=True))
    cmd(g, "assess", "Assess recorded evidence about a journal", lambda a: call("phdri.journals", "assess")(obj(a.file)), A("file"))

    g = group("project", "Project memory")
    P = lambda fn: (lambda a: fn(__import__("phdri.project", fromlist=["x"]), a))
    cmd(g, "init", "Start a project", P(lambda m, a: m.init(a.dir, a.title, a.discipline, a.approach)), A("dir"), A("--title", required=True), A("--discipline"), A("--approach"))
    cmd(g, "show", "Show items", P(lambda m, a: m.show(a.dir, a.role)), A("dir"), role)
    cmd(g, "report", "Progress report", P(lambda m, a: m.report(a.dir, a.role)), A("dir"), role)
    cmd(g, "add", "Add an item", P(lambda m, a: m.add(a.dir, a.role, a.type, js(a.data, "--data"))), A("dir"), role, A("--type", required=True), A("--data", required=True))
    cmd(g, "update", "Change an item", P(lambda m, a: m.update(a.dir, a.role, a.id, js(a.data, "--data"))), A("dir"), role, A("--id", required=True), A("--data", required=True))
    cmd(g, "history", "Show earlier versions of questions, methods and other items", P(lambda m, a: m.history(a.dir, a.role, a.id)), A("dir"), role, A("--id"))
    cmd(g, "share", "Write an encrypted copy of the supervisor's view", P(lambda m, a: m.share(a.dir, a.role, a.out)), A("dir"), role, A("--out", required=True))
    cmd(g, "export", "Export everything", P(lambda m, a: m.export(a.dir, a.role, a.out)), A("dir"), role, A("--out", required=True))
    cmd(g, "erase", "Erase the record", P(lambda m, a: m.erase(a.dir, a.role, a.confirm)), A("dir"), role, A("--confirm", required=True, metavar="TITLE"))

    g = group("workflow", "Research workflows")
    W = lambda fn: (lambda a: fn(__import__("phdri.workflow", fromlist=["x"]), a))
    cmd(g, "list", "List workflows", W(lambda m, a: m.list_workflows()))
    cmd(g, "plan", "Plan the steps for a study", W(lambda m, a: m.plan(a.id, a.discipline, a.approach, a.human, a.save)), A("id"), A("--discipline"), A("--approach", required=True),
        A("--human", action=argparse.BooleanOptionalAction, default=None, help="study involves people, personal data or animals"), A("--save", metavar="DIR", help="save the plan in a project folder"))
    cmd(g, "status", "Show progress", W(lambda m, a: m.status(a.dir)), A("dir"))
    cmd(g, "complete", "Record a finished step", W(lambda m, a: m.complete(a.dir, a.step, artifacts(a.artifact), a.confirmed_by)), A("dir"), A("--step", required=True), A("--artifact", action="append", metavar="NAME=PATH"), A("--confirmed-by"))

    g = group("discipline", "Discipline packs")
    cmd(g, "list", "List packs", lambda a: call("phdri.disciplines", "list_packs")())
    cmd(g, "show", "Show a pack", lambda a: call("phdri.disciplines", "show")(a.id), A("id"))
    cmd(g, "setting", "Settings of one skill (21 to 34) for a field", lambda a: call("phdri.disciplines", "setting")(a.id, a.skill), A("id"), A("--skill", required=True, help="number or name"))
    cmd(g, "fit", "Check a method against a discipline and approach", lambda a: call("phdri.disciplines", "fit")(a.discipline, a.approach, a.method), A("--discipline", required=True), A("--approach", required=True), A("--method", required=True))

    g = group("claims", "Claim ledger")
    cmd(g, "check", "Check a claim ledger", lambda a: call("phdri.integrity", "check_claims")(read_json(a.file)), A("file"))

    g = group("report", "Reports")
    cmd(g, "build", "Build a traceable report", lambda a: call("phdri.report", "build")(read_json(a.spec), a.out), A("spec"), A("--out", required=True))

    from phdri.commands import register_all

    register_all(group, cmd, A)
    return p


def main(argv=None) -> int:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    try:
        args = build_parser().parse_args(argv)
        out, code = {"ok": True, "result": clean(args.fn(args))}, 0
    except PhdriError as exc:
        out, code = {"ok": False, "error": exc.as_dict()}, 1
    except (OSError, MemoryError) as exc:
        out, code = {"ok": False, "error": {"code": "system_error", "message": f"{type(exc).__name__}: {exc}", "hint": "Check the disk, permissions and file size."}}, 1
    except (TypeError, KeyError, AttributeError, IndexError, ValueError, ArithmeticError) as exc:  # nearly always a value of the wrong kind in the input
        if os.environ.get("PHDRI_DEBUG"):
            raise
        out, code = {"ok": False, "error": {"code": "unexpected_input", "message": f"The input could not be used ({type(exc).__name__}: {str(exc)[:200]}).", "hint": "Compare the input with its documented shape in core/using-the-tools.md and schemas/. If it fits, this is a bug: set PHDRI_DEBUG=1 to see the full trace."}}, 1
    except Exception as exc:
        if os.environ.get("PHDRI_DEBUG"):
            raise
        out, code = {"ok": False, "error": {"code": "internal_error", "message": f"{type(exc).__name__}: {str(exc)[:300]}", "hint": "This is a bug. Set PHDRI_DEBUG=1 to see the full trace."}}, 1
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
