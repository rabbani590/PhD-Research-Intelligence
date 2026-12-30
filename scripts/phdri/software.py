"""Research software: reading code without running it, running its tests with a record of what really happened, benchmarks, and project skeletons.

inspect never executes the code. Only test and bench run something, and only a command that the researcher gave.
"""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

from .common import PhdriError, check_path, clean, need, now, read_json, write_atomic

LANG = {".py": "Python", ".r": "R", ".m": "MATLAB", ".c": "C", ".h": "C", ".cpp": "C++", ".cc": "C++", ".cxx": "C++", ".hpp": "C++", ".java": "Java"}
_SKIP = {"node_modules", "venv", ".venv", "env", "__pycache__", "build", "dist", "target", "renv", "packrat", "site-packages"}
_SECRET = re.compile(r"""(?i)\b(?:api[_-]?key|passw(?:or)?d|secret|token|access[_-]?key)\w*\s*(?:=|<-|:)\s*["'][^"'\s]{8,}["']|\bAKIA[0-9A-Z]{16}\b|-----BEGIN [A-Z ]*PRIVATE KEY""")
_PATH = re.compile(r"""["'](?:[A-Za-z]:\\\\?[^"']+|[A-Za-z]:/[^"']+|/(?:Users|home|mnt|media)/[^"']+|~/[^"']+)["']""")
_ALL = [("secret", _SECRET, "high", "Something that looks like a password or key.", "Remove it, change the key, and read it from the environment. It stays in the git history."),
        ("absolute_path", _PATH, "medium", "A path that exists only on one computer.", "Use a path relative to the project, or an argument.")]
_BY = {  # patterns per language, for code that Python cannot parse itself
    "R": [("workspace_wipe", r"\brm\s*\(\s*list\s*=\s*ls", "medium", "Clears the user's workspace and still leaves packages and options.", "Start a fresh session with Rscript."), ("setwd", r"\bsetwd\s*\(", "medium", "Changes the folder for everyone who runs it.", "Use a project file or relative paths."),
          ("attach", r"\battach\s*\(", "low", "Hidden name clashes.", "Use data= or with()."), ("t_f", r"[=(,]\s*[TF]\s*[,)]", "low", "T and F can be overwritten.", "Write TRUE and FALSE."), ("install", r"^\s*install\.packages\s*\(", "low", "Installs packages on the user's computer.", "List them in the README or renv.lock."),
          ("one_colon", r"\bfor\s*\(\s*\w+\s+in\s+1\s*:\s*(?:length|nrow|ncol)\s*\(", "medium", "Runs over 1 and 0 when the object is empty.", "Use seq_along() or seq_len().")],
    "MATLAB": [("workspace_wipe", r"^\s*clear\s+all\b|^\s*clear\s*;?\s*$", "low", "Clears the user's workspace.", "Put the work in a function."), ("eval", r"\beval(?:in|c)?\s*\(", "medium", "Text is run as code.", "Use function handles or dynamic field names."), ("float_equal", r"\bif\b[^=%\n]*==\s*\d+\.\d+", "medium", "Decimals rarely match exactly.", "Compare with a tolerance."), ("cd", r"^\s*cd\s*[( ]", "low", "Changes the user's folder.", "Use fullfile.")],
    "C": [("unsafe_call", r"\b(?:gets|strcpy|strcat|sprintf|vsprintf)\s*\(", "high", "Can write past the end of a buffer.", "Use fgets, snprintf or a checked copy."), ("malloc_unchecked", r"=\s*(?:\([^)]*\)\s*)?(?:malloc|calloc|realloc)\s*\(", "low", "Memory calls can fail.", "Check for NULL and free it."), ("scanf_string", r"\bscanf\s*\([^)]*%s", "high", "No limit on the input length.", "Give a width, such as %63s."),
          ("float_equal", r"\bif\s*\([^)]*==\s*\d+\.\d+", "medium", "Decimals rarely match exactly.", "Compare with a tolerance."), ("system", r"\bsystem\s*\(", "medium", "Runs a shell command.", "Avoid it, and never build it from input.")],
    "Java": [("catch_all", r"\bcatch\s*\(\s*(?:final\s+)?(?:Exception|Throwable)\b", "medium", "Hides every kind of failure.", "Catch the exceptions you expect."), ("string_equal", r"==\s*\"|\"\s*==", "high", "Compares references and not text.", "Use equals()."), ("empty_catch", r"\bcatch\s*\([^)]*\)\s*\{\s*\}", "high", "A failure disappears without a trace.", "Log it or throw it again."),
             ("unseeded", r"\bnew\s+Random\s*\(\s*\)|\bMath\.random\s*\(", "medium", "Random numbers without a seed.", "Use new Random(seed).")],
}
_BY["C++"] = _BY["C"] + [("raw_new", r"=\s*new\s+\w", "low", "Memory that must be freed by hand.", "Use std::unique_ptr or a container."), ("using_std_header", r"^\s*using\s+namespace\s+std", "low", "In a header this leaks into every user.", "Write std:: in headers.")]
_FUN = {"R": r"[\w.]+\s*(?:<-|=)\s*function\s*\(", "MATLAB": r"^\s*function\b", "C": r"^[A-Za-z_][\w\s*]*\s+\*?\w+\s*\([^;]*\)\s*\{", "Java": r"\b(?:public|private|protected|static)[\w\s<>\[\],]*\s+\w+\s*\([^;]*\)\s*(?:throws [\w, ]+)?\{"}
_FUN["C++"] = _FUN["C"]
_SEEDS = {"MATLAB": (r"\b(?:rand|randn|randi|randperm)\s*\(", r"\brng\s*\("), "C": (r"\brand\s*\(\s*\)", r"\bsrand\s*\("), "C++": (r"\brand\s*\(\s*\)|std::(?:mt19937|default_random_engine)\s+\w+\s*;|random_device", r"\bsrand\s*\(|std::(?:mt19937(?:_64)?|default_random_engine)\s+\w+\s*[({]\s*\d")}


def _strip(text, lang):
    """Blank out comments, keeping line numbers."""
    keep = lambda m: re.sub(r"[^\n]", " ", m[0])
    if lang in ("C", "C++", "Java"):
        return re.sub(r"/\*.*?\*/|//[^\n]*", keep, text, flags=re.S)
    return re.sub(r"(?m)#.*$" if lang in ("R", "Python") else r"(?m)%.*$", keep, text)


class _Py(ast.NodeVisitor):
    def __init__(self):
        self.out, self.functions, self.imports, self.long, self.undocumented = [], 0, set(), [], 0

    def say(self, node, kind, weight, why, fix):
        self.out.append({"line": node.lineno, "kind": kind, "weight": weight, "why": why, "fix": fix})

    def _fn(self, n):
        self.functions += 1
        if not ast.get_docstring(n) and not n.name.startswith("_") and not n.name.startswith("test"):
            self.undocumented += 1
        for d in n.args.defaults + [d for d in n.args.kw_defaults if d]:
            if isinstance(d, (ast.List, ast.Dict, ast.Set)):
                self.say(d, "mutable_default", "high", f"The default of '{n.name}' is shared between calls, so results can depend on earlier calls.", "Use None and create it inside.")
        paths = 1 + sum(isinstance(x, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.IfExp, ast.comprehension)) for x in ast.walk(n)) + sum(len(x.values) - 1 for x in ast.walk(n) if isinstance(x, ast.BoolOp))
        size = (n.end_lineno or n.lineno) - n.lineno + 1
        if paths > 15 or size > 100:
            self.long.append({"function": n.name, "line": n.lineno, "lines": size, "paths": paths})
        self.generic_visit(n)

    visit_FunctionDef = visit_AsyncFunctionDef = _fn

    def visit_Import(self, n):
        self.imports |= {a.name.split(".")[0] for a in n.names}

    def visit_ImportFrom(self, n):
        if n.module and not n.level:
            self.imports.add(n.module.split(".")[0])
        if any(a.name == "*" for a in n.names):
            self.say(n, "star_import", "low", "Names appear from nowhere and can replace others.", "Import what you use.")

    def visit_ExceptHandler(self, n):
        if n.type is None or (isinstance(n.type, ast.Name) and n.type.id in ("Exception", "BaseException") and all(isinstance(b, (ast.Pass, ast.Continue)) for b in n.body)):
            self.say(n, "hidden_error", "high", "Errors disappear, and the analysis goes on with wrong data.", "Catch the error you expect, and record it.")
        self.generic_visit(n)

    def visit_Compare(self, n):
        if any(isinstance(o, (ast.Eq, ast.NotEq)) for o in n.ops) and any(isinstance(c, ast.Constant) and isinstance(c.value, float) and c.value % 1 for c in [n.left, *n.comparators]):
            self.say(n, "float_equal", "medium", "Decimals rarely match exactly.", "Use math.isclose.")
        self.generic_visit(n)

    def visit_Call(self, n):
        f = ast.unparse(n.func)
        if f in ("eval", "exec"):
            self.say(n, "eval", "high", "Text is run as code.", "Parse the text, for example with ast.literal_eval.")
        if f in ("pickle.load", "pickle.loads", "joblib.load") or (f == "torch.load" and not any(k.arg == "weights_only" for k in n.keywords)):
            self.say(n, "unsafe_load", "medium", "Loading such a file can run code from it.", "Load only your own files, or use a data format.")
        if f == "yaml.load" and not any(k.arg == "Loader" for k in n.keywords):
            self.say(n, "unsafe_load", "medium", "Can create any object.", "Use yaml.safe_load.")
        if f.startswith("subprocess.") and any(k.arg == "shell" and isinstance(k.value, ast.Constant) and k.value.value for k in n.keywords) or f == "os.system":
            self.say(n, "shell", "high", "A file name can become a command.", "Pass a list of arguments without a shell.")
        self.generic_visit(n)

    def visit_Assert(self, n):
        if isinstance(n.test, ast.Tuple) and n.test.elts:
            self.say(n, "assert_tuple", "high", "This check always passes.", "Remove the brackets.")
        self.generic_visit(n)


def _declared(root: Path) -> tuple[dict, list]:
    """Python packages that the project declares, with their version rule."""
    got, files = {}, []
    for f in sorted(root.glob("requirements*.txt")):
        files.append(f.name)
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"\s*([A-Za-z0-9][\w.-]*)\s*(?:\[[^\]]*\])?\s*([=<>~!][^#;]*)?", line)
            if m and not line.lstrip().startswith(("#", "-")):
                got[re.sub(r"[-_.]+", "-", m[1]).lower()] = (m[2] or "").strip()
    p = root / "pyproject.toml"
    if p.is_file():
        files.append(p.name)
        t = p.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"(?ms)^\s*(?:dependencies|\w+)\s*=\s*\[(.*?)\]", t):
            for s in re.findall(r"""["']([A-Za-z0-9][\w.-]*)(?:\[[^\]]*\])?\s*([=<>~!][^"';]*)?""", m[1]):
                got.setdefault(re.sub(r"[-_.]+", "-", s[0]).lower(), s[1].strip())
    for n in ("environment.yml", "environment.yaml", "Pipfile.lock", "poetry.lock", "uv.lock", "renv.lock", "DESCRIPTION", "pom.xml", "build.gradle", "CMakeLists.txt"):
        if (root / n).is_file():
            files.append(n)
            if n.startswith("environment"):
                for m in re.finditer(r"(?m)^\s*-\s*([A-Za-z][\w.-]*)\s*(=+[\w.*]+)?\s*$", (root / n).read_text(encoding="utf-8", errors="replace")):
                    got.setdefault(m[1].lower().replace("_", "-"), m[2] or "")
    return got, files


_ALIAS = {"sklearn": "scikit-learn", "cv2": "opencv-python", "PIL": "pillow", "yaml": "pyyaml", "bs4": "beautifulsoup4", "skimage": "scikit-image", "docx": "python-docx", "Bio": "biopython", "osgeo": "gdal", "serial": "pyserial", "dateutil": "python-dateutil", "dotenv": "python-dotenv", "attr": "attrs", "pptx": "python-pptx", "fitz": "pymupdf"}


def inspect(path) -> dict:
    """Read a project or one file and list what a careful reviewer would ask about. Nothing is run."""
    from .documents import read_text
    from .repro import scan_seeds

    root = check_path(path)
    base = root if root.is_dir() else root.parent
    files = [root] if root.is_file() else sorted(f for f in root.rglob("*") if f.suffix.lower() in LANG and f.is_file() and not any(q in _SKIP or q.startswith(".") for q in f.relative_to(root).parts[:-1]))
    if not files or files[0].suffix.lower() not in LANG:
        raise PhdriError("no_scripts", "No Python, R, MATLAB, C, C++ or Java files were found.")
    over, files = max(0, len(files) - 2000), files[:2000]
    rows, imports, big, tests, local = [], set(), [], [], {f.stem for f in files} | {f.parent.name for f in files}
    count = {}
    for f in files:
        lang, rel = LANG[f.suffix.lower()], f.relative_to(base).as_posix()
        if f.stat().st_size > 2_000_000:
            rows.append({"file": rel, "line": None, "kind": "too_large", "weight": "low", "why": "Larger than 2 MB, so it was not read.", "fix": "Data do not belong in code files."})
            continue
        text = read_text(f)
        c = count.setdefault(lang, {"files": 0, "lines": 0, "functions": 0})
        c["files"] += 1
        c["lines"] += sum(bool(l.strip()) for l in text.splitlines())
        if re.search(r"(?:^|/)tests?(?:/|$)|(?:^|/)(?:test[_-]|Test)|(?:_test|Test|Tests|\.test)\.\w+$", rel):
            tests.append(rel)
        plain = _strip(text, lang) if lang != "Python" else text
        for kind, rx, w, why, fix in _ALL + [(k, re.compile(r, re.M), w, y, x) for k, r, w, y, x in _BY.get(lang, [])]:
            for n, m in enumerate(rx.finditer(plain)):
                if n == 5:
                    break
                rows.append({"file": rel, "line": plain[:m.start()].count("\n") + 1 + (len(m[0]) - len(m[0].lstrip("\n"))), "kind": kind, "weight": w, "why": why, "fix": fix})
        if lang == "Python":
            try:
                v = _Py()
                v.visit(ast.parse(text.lstrip("\ufeff")))
            except (SyntaxError, ValueError, RecursionError) as exc:
                rows.append({"file": rel, "line": getattr(exc, "lineno", None), "kind": "syntax_error", "weight": "high", "why": f"Python cannot read this file: {str(exc)[:120]}", "fix": "Correct it before anything else."})
                continue
            c["functions"] += v.functions
            imports |= v.imports
            rows += [{"file": rel, **x} for x in v.out]
            big += [{"file": rel, **x} for x in v.long]
            c["undocumented"] = c.get("undocumented", 0) + v.undocumented
        else:
            c["functions"] += len(re.findall(_FUN[lang], plain, re.M))
            if lang in _SEEDS and re.search(_SEEDS[lang][0], plain) and not re.search(_SEEDS[lang][1], plain):
                rows.append({"file": rel, "line": plain[:re.search(_SEEDS[lang][0], plain).start()].count("\n") + 1, "kind": "unseeded", "weight": "medium", "why": "Random numbers without a seed.", "fix": "Set and record a seed."})
        if lang in ("Python", "R"):
            s = scan_seeds([f])["files"][0]
            if s["state"] in ("no seed", "seed set after first use", "a generator without a seed"):
                rows.append({"file": rel, "line": s["random_lines"][0], "kind": "unseeded", "weight": "medium", "why": f"Random numbers: {s['state']}.", "fix": "Set and record a seed before the first use."})
    got, dep = _declared(base)
    std = set(sys.stdlib_module_names)
    used = {re.sub(r"[-_.]+", "-", _ALIAS.get(i, i)).lower() for i in imports if i not in std and i not in local and not (base / i).exists()}
    have = lambda *n: any(any(base.glob(x)) for x in n)
    readme = next((p for p in base.glob("[Rr][Ee][Aa][Dd][Mm][Ee]*") if p.is_file()), None)
    rt = read_text(readme) if readme else ""
    project = {"readme": bool(readme), "says_how_to_run": bool(re.search(r"(?i)\b(usage|how to (?:run|use)|quick ?start|getting started|run(?:ning)?)\b", rt)), "licence": have("LICEN[CS]E*", "COPYING*"), "citation": have("CITATION*"), "tests": len(tests), "dependency_files": dep,
               "locked_versions": have("*.lock", "renv.lock") or (bool(got) and all(v.startswith("==") or re.match(r"=\d", v) for v in got.values())), "version_control": (base / ".git").exists(), "ignores_files": have(".gitignore"), "continuous_integration": have(".github/workflows/*.y*ml", ".gitlab-ci.yml")}
    licences = {}
    import importlib.metadata as md

    for n in sorted(used | set(got)):
        try:
            m = md.metadata(n)
            licences[n] = {"installed": m["Version"], "licence": (m.get("License-Expression") or next((c.split("::")[-1].strip() for c in m.get_all("Classifier") or [] if c.startswith("License ::")), None) or (m.get("License") or "not stated").splitlines()[0])[:80]}
        except md.PackageNotFoundError:
            pass
    copyleft = [n for n, v in licences.items() if re.search(r"(?i)\b(?:A?GPL|GNU (?:Affero )?General)", v["licence"]) and not re.search(r"(?i)LGPL|Lesser", v["licence"])]
    todo = ([] if readme else ["Write a README: purpose, installation, how to run, example with expected output."]) + ([] if project["licence"] else ["Choose a licence. Without one, others may not reuse the code."]) + ([] if tests else ["There are no tests. Start with one known result."]) + \
           ([] if dep else ["Dependencies are not declared."]) + ([] if project["citation"] or not readme else ["Add CITATION.cff so that the software can be cited."]) + ([] if project["version_control"] or root.is_file() else ["The folder is not under version control."])
    order = {"high": 0, "medium": 1, "low": 2}
    rows.sort(key=lambda r: (order[r["weight"]], r["file"], r["line"] or 0))
    return clean({"root": base.name, "languages": count, "findings": rows[:300], "by_weight": {w: sum(r["weight"] == w for r in rows) for w in order}, "long_functions": big[:30], "project": project,
                  "dependencies": {"imported_not_declared": sorted(used - set(got)) if dep else sorted(used), "declared_not_imported": sorted(set(got) - used) if used else [], "without_version_rule": sorted(k for k, v in got.items() if not v), "licences": licences, "strong_copyleft": copyleft},
                  "to_do": todo, "files_not_read": over, "executed": False, "note": "The code was read, not run. Python is parsed; other languages are searched by pattern, so some findings are wrong and some faults are missed. Whether the method is right needs a person and a known result."})


# ---- tests

def test(folder, argv=None, timeout=1800, out=None) -> dict:
    """Run the project's own tests and report the real result. Without a command, one is chosen from the files present."""
    import tempfile

    from .repro import _SECRET as SEC, _execute, _git

    root = check_path(folder)
    argv = [a for a in argv or [] if a != "--"]
    chosen = bool(argv)
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp) / "r.xml"
        if not argv:
            if any(root.rglob("test_*.py")) or any(root.rglob("*_test.py")):
                argv = ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
            elif (root / "tests" / "testthat").is_dir():
                argv = ["Rscript", "-e", "testthat::test_dir('tests/testthat', stop_on_failure = TRUE)"]
            elif any((root / "tests").glob("*.R")):
                argv = ["Rscript", next((f"tests/{n}" for n in ("run.R", "test.R") if (root / "tests" / n).is_file()), "tests/" + sorted(f.name for f in (root / "tests").glob("*.R"))[0])]
            elif (root / "pom.xml").is_file():
                argv = ["mvn", "-q", "test"]
            elif (root / "build" / "CTestTestfile.cmake").is_file():
                argv = ["ctest", "--test-dir", "build", "--output-on-failure"]
            elif (root / "Makefile").is_file() and re.search(r"(?m)^test\s*:", (root / "Makefile").read_text(errors="replace")):
                argv = ["make", "test"]
            elif (root / "CMakeLists.txt").is_file():
                raise PhdriError("not_built", "The CMake project has not been built.", "Run: cmake -B build && cmake --build build, and then this command again.")
            else:
                raise PhdriError("no_tests", "No tests were recognised.", "Give the command after two dashes, for example: software test . -- Rscript tests/run.R")
        if any(SEC.search(a) for a in argv):
            raise PhdriError("secret_in_command", "The command seems to hold a password or key.", "Pass secrets through environment variables.")
        run = argv + ([f"--junitxml={xml}"] if "pytest" in argv or argv[0] == "pytest" else [])
        r = _execute(root, run, None, timeout)
        counts = None
        if xml.is_file():
            s = need("defusedxml.ElementTree", "defusedxml").parse(xml).getroot()
            s = s if s.tag == "testsuite" else s[0]
            n = {k: int(s.get(k, 0)) for k in ("tests", "failures", "errors", "skipped")}
            counts = {"run": n["tests"] - n["skipped"], "passed": n["tests"] - n["failures"] - n["errors"] - n["skipped"], "failed": n["failures"], "errors": n["errors"], "skipped": n["skipped"], "failing": [f"{c.get('classname')}.{c.get('name')}" for c in s.iter("testcase") if c.find("failure") is not None or c.find("error") is not None][:50]}
    no = r["exit_code"] == 5 and "pytest" in argv or (counts and counts["run"] == 0)
    rec = {"at": now(), "command": argv, "chosen_by": "researcher" if chosen else "files present", "result": "no_tests_ran" if no else {"succeeded": "passed", "failed": "failed", "timed_out": "timed_out"}[r["status"]], "exit_code": r["exit_code"], "seconds": r["seconds"], "counts": counts, "git": _git(root) if (root / ".git").exists() else None, "output_end": r["stdout"], "errors_end": r["stderr"],
           "note": "This is what the command returned on this computer now. Passing tests show only what the tests check." + ("" if counts else " The number of tests is not known for this tool: see the output.")}
    if out:
        write_atomic(out, json.dumps(clean(rec), indent=2, ensure_ascii=False))
    return clean(rec)


# ---- benchmarks

def bench(folder, commands: list[str], sizes=None, repeats=5, warmup=1, timeout=600, out=None) -> dict:
    """Time one or more commands in turn, in mixed order. {n} in a command is replaced by each size."""
    import random
    import shlex

    from .repro import _execute, capture

    if not commands or repeats < 3:
        raise PhdriError("invalid_input", "Give at least one command and three repeats.")
    if len(set(commands)) < len(commands):
        raise PhdriError("invalid_input", "The same command is given twice.")
    sizes = sizes or [None]
    if sizes != [None] and not all("{n}" in c for c in commands):
        raise PhdriError("invalid_input", "With sizes, every command needs {n}.")
    if len(sizes) * len(commands) * (repeats + warmup) > 2000:
        raise PhdriError("invalid_input", "More than 2,000 runs were asked for.")
    rng, runs = random.Random(0), []
    for n in sizes:
        for k in range(repeats + warmup):
            for i in rng.sample(range(len(commands)), len(commands)):
                r = _execute(folder, [a.replace("{n}", str(n)) for a in shlex.split(commands[i])], None, timeout)
                if r["status"] != "succeeded":
                    raise PhdriError("run_failed", f"'{commands[i]}' {r['status'].replace('_', ' ')}" + (f" at size {n}" if n is not None else "") + f": {r['stderr'][-300:]}", "Correct it before measuring. No time was reported.")
                if k >= warmup:
                    runs.append({"command": i, "size": n, "seconds": round(r["elapsed"], 5), "output": r["stdout_sha256"]})
    env = capture()
    d = {"commands": commands, "repeats": repeats, "warmup": warmup, "runs": runs, "computer": {k: env[k] for k in ("python", "platform", "machine") if k in env}, "at": now(), "resolution_seconds": .001}
    if out:
        write_atomic(out, json.dumps(clean(d), indent=1))
    return analyse(d)


def analyse(d: dict, seed=0) -> dict:
    """Medians, spread, growth with size and ratios from recorded times. d: {"commands": [...], "runs": [{"command": 0, "size": 100, "seconds": 0.5}]}"""
    np = need("numpy")
    cmds, runs = d.get("commands"), d.get("runs")
    if not isinstance(cmds, list) or not isinstance(runs, list) or not runs or any(not isinstance(r, dict) or not isinstance(r.get("seconds"), (int, float)) or r["seconds"] < 0 or r.get("command") not in range(len(cmds)) for r in runs):
        raise PhdriError("invalid_input", "Give 'commands' and 'runs' with command (its position, from 0), size and seconds.")
    rng, rows, res = np.random.default_rng(seed), [], d.get("resolution_seconds", 0)
    sizes = sorted({r.get("size") for r in runs}, key=lambda x: (x is None, x))
    T = {(i, n): np.array([r["seconds"] for r in runs if r["command"] == i and r.get("size") == n], float) for i in range(len(cmds)) for n in sizes}
    for (i, n), t in T.items():
        if not len(t):
            raise PhdriError("invalid_input", f"There is no time for '{cmds[i]}' at size {n}.")
        rows.append({"command": cmds[i], "size": n, "runs": len(t), "median": np.median(t), "q1": np.quantile(t, .25), "q3": np.quantile(t, .75), "fastest": t.min(), "slowest": t.max(), "too_fast_to_measure": bool(np.median(t) < 20 * res)})
    grow = []
    if len([n for n in sizes if isinstance(n, (int, float)) and n > 0]) >= 3:
        st = need("scipy.stats", "scipy")
        for i, c in enumerate(cmds):
            x, y = np.log(np.array(sizes, float)), np.log(np.maximum([np.median(T[(i, n)]) for n in sizes], 1e-9))
            f = st.linregress(x, y)
            h = st.t.ppf(.975, len(x) - 2) * f.stderr
            grow.append({"command": c, "exponent": f.slope, "ci95": [f.slope - h, f.slope + h], "r_squared": f.rvalue ** 2, "reads": f"Time grows about as size to the power {f.slope:.2f} in this range."})
    comp = []
    for n in sizes:
        for i in range(1, len(cmds)):
            a, b = T[(0, n)], T[(i, n)]
            if min(len(a), len(b)) < 3 or not np.median(b):
                continue
            bs = np.median(a[rng.integers(0, len(a), (4000, len(a)))], axis=1) / np.maximum(np.median(b[rng.integers(0, len(b), (4000, len(b)))], axis=1), 1e-12)
            lo, hi = np.percentile(bs, [2.5, 97.5])
            comp.append({"size": n, "first": cmds[0], "second": cmds[i], "ratio_of_medians": np.median(a) / np.median(b), "ci95": [lo, hi], "reads": "second is faster" if lo > 1 else "first is faster" if hi < 1 else "no clear difference"})
    diff = [n for n in sizes if len({r.get("output") for r in runs if r.get("size") == n}) > 1] if all(r.get("output") for r in runs) else None
    return clean({"times": rows, "growth": grow, "comparisons": comp, "sizes_with_different_output": diff, "computer": d.get("computer"), "measured_at": d.get("at"),
                  "note": "Times include starting the program and hold for this computer and load. " + (("The commands print different output, so check that they solve the same problem. " if diff else "") if diff is not None else "") + "An exponent describes the sizes measured and is not a proof of complexity. With few runs, the intervals are rough."})


# ---- skeletons

def scaffold(folder, language, name, author=None) -> dict:
    """A small project that others can install, test and cite, with one real test."""
    key = {"python": "python", "r": "r", "matlab": "matlab", "c": "c", "c++": "cpp", "cpp": "cpp", "java": "java"}.get(str(language).lower())
    if not key:
        raise PhdriError("invalid_input", f"No skeleton for '{language}'.", "Use python, r, matlab, c, cpp or java.")
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,40}", name or ""):
        raise PhdriError("invalid_input", "Use a short name in lower case letters, digits and underscores.")
    root = check_path(folder, must_exist=False)
    if root.exists() and any(root.iterdir()):
        raise PhdriError("would_overwrite", f"'{root.name}' is not empty.", "Choose a new folder.")
    N = "".join(w.capitalize() for w in name.split("_"))
    run = {"python": "python -m pip install -e .[test]\npython -m pytest", "r": "Rscript tests/run.R", "matlab": "runtests('tests')", "c": "make test", "cpp": "cmake -B build && cmake --build build && ctest --test-dir build --output-on-failure", "java": "mvn test"}[key]
    F = {"README.md": f"# {name}\n\nWhat it does, in two sentences.\n\n## Install and test\n\n```\n{run}\n```\n\n## Use\n\nShow one example with its expected output.\n\n## Data\n\nWhere the data come from, and what may be shared. Raw data stay out of this repository.\n\n## Cite\n\nSee CITATION.cff.\n\n## Licence\n\nChoose one with your institution and add a LICENSE file.\n",
         "CITATION.cff": f"cff-version: 1.2.0\nmessage: If you use this software, please cite it.\ntitle: {name}\nversion: 0.1.0\nauthors:\n  - name: {json.dumps(author or 'TO COMPLETE')}\n", ".gitignore": "data/raw/\n*.key\n.env\nbuild/\n__pycache__/\n.Rhistory\ntarget/\n*.asv\n*.egg-info/\n", "CHANGELOG.md": "# Changelog\n\n## 0.1.0\n\nFirst version.\n"}
    F |= {"python": {"pyproject.toml": f'[build-system]\nrequires = ["setuptools>=68"]\nbuild-backend = "setuptools.build_meta"\n\n[project]\nname = "{name}"\nversion = "0.1.0"\nrequires-python = ">=3.10"\ndependencies = []\n\n[project.optional-dependencies]\ntest = ["pytest>=8"]\n\n[tool.pytest.ini_options]\npythonpath = ["src"]\n',
                     f"src/{name}/__init__.py": f'"""{name}."""\nfrom .core import mean\n\n__all__ = ["mean"]\n', f"src/{name}/core.py": '"""Core calculations."""\nfrom math import fsum\n\n\ndef mean(values):\n    """Arithmetic mean. Raises ValueError for an empty input."""\n    values = list(values)\n    if not values:\n        raise ValueError("mean of nothing")\n    return fsum(values) / len(values)\n',
                     "tests/test_core.py": f"import pytest\n\nfrom {name} import mean\n\n\ndef test_known_value():\n    assert mean([1, 2, 6]) == pytest.approx(3)\n\n\ndef test_empty_input_is_an_error():\n    with pytest.raises(ValueError):\n        mean([])\n"},
          "r": {"DESCRIPTION": f"Package: {name.replace('_', '.')}\nTitle: What It Does\nVersion: 0.1.0\nDescription: What it does, in one paragraph.\nLicense: file LICENSE\nEncoding: UTF-8\n", "R/core.R": '# Arithmetic mean. Stops for an empty input.\nmean_value <- function(x) {\n  if (length(x) == 0) stop("mean of nothing")\n  sum(x) / length(x)\n}\n',
                "tests/run.R": 'source("R/core.R")\nstopifnot(isTRUE(all.equal(mean_value(c(1, 2, 6)), 3)))\nstopifnot(inherits(try(mean_value(numeric(0)), silent = TRUE), "try-error"))\ncat("2 checks passed\\n")\n'},
          "matlab": {f"src/{name}.m": f"function m = {name}(x)\n%{name.upper()} Arithmetic mean. Errors for an empty input.\nif isempty(x)\n    error('{name}:empty', 'mean of nothing');\nend\nm = sum(x(:)) / numel(x);\nend\n",
                     f"tests/test_{name}.m": f"function tests = test_{name}\ntests = functiontests(localfunctions);\nend\n\nfunction setupOnce(~)\naddpath(fullfile(fileparts(mfilename('fullpath')), '..', 'src'));\nend\n\nfunction testKnownValue(t)\nverifyEqual(t, {name}([1 2 6]), 3, 'AbsTol', 1e-12);\nend\n\nfunction testEmpty(t)\nverifyError(t, @() {name}([]), '{name}:empty');\nend\n"},
          "c": {f"src/{name}.h": f"#ifndef {name.upper()}_H\n#define {name.upper()}_H\n#include <stddef.h>\n\n/* Writes the mean to *out. Returns 0, or 1 when n is 0. */\nint {name}_mean(const double *x, size_t n, double *out);\n#endif\n", f"src/{name}.c": f'#include "{name}.h"\n\nint {name}_mean(const double *x, size_t n, double *out) {{\n    double sum = 0.0;\n    if (n == 0) return 1;\n    for (size_t i = 0; i < n; i++) sum += x[i];\n    *out = sum / (double)n;\n    return 0;\n}}\n',
                "tests/test.c": f'#include <math.h>\n#include <stdio.h>\n#include "../src/{name}.h"\n\nint main(void) {{\n    const double x[] = {{1, 2, 6}};\n    double m = 0;\n    if ({name}_mean(x, 3, &m) != 0 || fabs(m - 3.0) > 1e-12) {{ puts("known value failed"); return 1; }}\n    if ({name}_mean(x, 0, &m) != 1) {{ puts("empty input failed"); return 1; }}\n    puts("2 checks passed");\n    return 0;\n}}\n',
                "Makefile": f"CC ?= cc\nCFLAGS ?= -std=c11 -O2 -Wall -Wextra -Werror\n\ntest: build/test\n\t./build/test\n\nbuild/test: src/{name}.c src/{name}.h tests/test.c\n\tmkdir -p build\n\t$(CC) $(CFLAGS) src/{name}.c tests/test.c -lm -o build/test\n\n.PHONY: test\n"},
          "cpp": {f"src/{name}.hpp": f"#pragma once\n#include <numeric>\n#include <stdexcept>\n#include <vector>\n\nnamespace {name} {{\n/// Arithmetic mean. Throws std::invalid_argument for an empty input.\ninline double mean(const std::vector<double>& x) {{\n    if (x.empty()) throw std::invalid_argument(\"mean of nothing\");\n    return std::accumulate(x.begin(), x.end(), 0.0) / static_cast<double>(x.size());\n}}\n}}  // namespace {name}\n",
                  "tests/test.cpp": f'#include <cmath>\n#include <iostream>\n#include "../src/{name}.hpp"\n\nint main() {{\n    if (std::abs({name}::mean({{1, 2, 6}}) - 3.0) > 1e-12) return 1;\n    try {{\n        {name}::mean({{}});\n        return 1;\n    }} catch (const std::invalid_argument&) {{\n    }}\n    std::cout << "2 checks passed\\n";\n}}\n',
                  "CMakeLists.txt": f"cmake_minimum_required(VERSION 3.16)\nproject({name} CXX)\nset(CMAKE_CXX_STANDARD 17)\nenable_testing()\nadd_executable(unit tests/test.cpp)\nadd_test(NAME unit COMMAND unit)\n"},
          "java": {f"src/main/java/{name}/Core.java": f"package {name};\n\n/** Core calculations. */\npublic final class Core {{\n    private Core() {{ }}\n\n    /** Arithmetic mean. Throws IllegalArgumentException for an empty input. */\n    public static double mean(double[] x) {{\n        if (x.length == 0) throw new IllegalArgumentException(\"mean of nothing\");\n        double sum = 0;\n        for (double v : x) sum += v;\n        return sum / x.length;\n    }}\n}}\n",
                   f"src/test/java/{name}/CoreTest.java": f"package {name};\n\nimport static org.junit.jupiter.api.Assertions.*;\nimport org.junit.jupiter.api.Test;\n\nclass CoreTest {{\n    @Test void knownValue() {{ assertEquals(3.0, Core.mean(new double[] {{1, 2, 6}}), 1e-12); }}\n    @Test void emptyInput() {{ assertThrows(IllegalArgumentException.class, () -> Core.mean(new double[0])); }}\n}}\n",
                   "pom.xml": f'<project xmlns="http://maven.apache.org/POM/4.0.0">\n  <modelVersion>4.0.0</modelVersion>\n  <groupId>{name}</groupId>\n  <artifactId>{name}</artifactId>\n  <version>0.1.0</version>\n  <properties>\n    <maven.compiler.release>17</maven.compiler.release>\n    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>\n  </properties>\n  <dependencies>\n    <dependency>\n      <groupId>org.junit.jupiter</groupId>\n      <artifactId>junit-jupiter</artifactId>\n      <version>5.10.2</version>\n      <scope>test</scope>\n    </dependency>\n  </dependencies>\n  <build>\n    <plugins>\n      <plugin>\n        <artifactId>maven-surefire-plugin</artifactId>\n        <version>3.2.5</version>\n      </plugin>\n    </plugins>\n  </build>\n</project>\n'}}[key]
    for f, t in F.items():
        write_atomic(root / f, t)
    return {"folder": str(root), "language": key, "files": sorted(F), "test_command": run.replace("\n", " && "), "tested_here": False, "note": f"Nothing was run. Run the test command yourself, or use: software test. Replace the example function{' in ' + N if key == 'java' else ''} with your own and keep a test with a known result."}


def load_runs(path) -> dict:
    d = read_json(path)
    if not isinstance(d, dict):
        raise PhdriError("invalid_input", "The file holds no benchmark record.")
    return d
