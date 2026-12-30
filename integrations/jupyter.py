"""Write a notebook that repeats an analysis. The notebook is saved without results; the researcher runs it."""
from __future__ import annotations

import json
import os
from pathlib import Path

from phdri import ROOT
from phdri.common import PhdriError, check_path, sha256, write_atomic
from phdri.stats import TESTS


def write_notebook(dataset, analyses: list[dict], out, title: str = "Analysis") -> dict:
    """analyses: [{"test": name, "params": {...}, "note": optional text}]"""
    p, dst = check_path(dataset), check_path(out, must_exist=False)
    if dst.suffix != ".ipynb":
        raise PhdriError("bad_format", "The output file must end in .ipynb.")
    if not analyses:
        raise PhdriError("invalid_input", "Give at least one analysis.")
    cells = []

    def add(kind, text):
        c = {"cell_type": kind, "id": f"cell-{len(cells)}", "metadata": {}, "source": text.splitlines(keepends=True)}
        cells.append(c if kind == "markdown" else {**c, "execution_count": None, "outputs": []})

    digest = sha256(p)
    try:
        data = Path(os.path.relpath(p, dst.parent)).as_posix()
    except ValueError:  # another drive on Windows
        data = str(p)
    home = Path.home().resolve()
    here = f"Path.home() / {ROOT.relative_to(home).as_posix()!r}" if home in ROOT.parents else f"Path({str(ROOT)!r})"
    add("markdown", f"# {title}\n\nDataset: `{p.name}`  \nSHA-256: `{digest}`\n\nRun the cells in order. No results are stored in this file until you do.")
    add("code", f"import hashlib, json, os, sys\nfrom pathlib import Path\n\n# On another computer, set PHDRI_HOME to the folder of the plugin.\nPLUGIN = Path(os.environ['PHDRI_HOME']) if os.environ.get('PHDRI_HOME') else {here}\nsys.path.insert(0, str(PLUGIN / 'scripts'))\nfrom phdri import datasets, stats\n\nDATA = {data!r}  # seen from the folder of this notebook\n"
                f"assert hashlib.sha256(open(DATA, 'rb').read()).hexdigest() == {digest!r}, 'The dataset has changed'\nshow = lambda r: print(json.dumps(r, indent=2, ensure_ascii=False))")
    add("code", "show(datasets.profile(DATA))")
    for a in analyses:
        if a.get("test") not in TESTS:
            raise PhdriError("unknown_test", f"Unknown test '{a.get('test')}'.", ", ".join(TESTS))
        add("markdown", f"## {a['test']}\n\n{a.get('note') or 'State the hypothesis or question that this test answers.'}")
        add("code", f"show(stats.run({a['test']!r}, {a.get('params', {})!r}, path=DATA))")
    nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
    write_atomic(dst, json.dumps(nb, indent=1, ensure_ascii=False))
    return {"notebook": str(dst), "cells": len(cells), "executed": False}
