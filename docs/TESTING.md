# Testing

What is tested, how to repeat it, and what a green result does and does not mean.

## Quick start

```
git clone https://github.com/rabbani590/phd-research-intelligence
cd phd-research-intelligence
python -m pip install -r requirements-dev.txt
python -m pytest -n auto
```

It takes about a minute. Tests that need R, Tesseract, a C compiler or Claude Code are skipped, with the reason, when the program is missing: add `-rs` to see them.

## Layers

| Layer | Where | Question |
|---|---|---|
| Unit and integration tests | `tests/test_*.py` | Does each part do what it says? |
| Benchmark scenarios, 407 | `tests/benchmarks/*.yaml` | Does a task with a known answer give that answer? |
| Academic scenarios, 216 | `validation/scenarios/*.yaml` | Does it do so in eight fields and nine kinds of work? See [Academic validation](ACADEMIC_VALIDATION.md) |
| Comparison with R | `scripts/r_comparison.py`, `scripts/meta_check.py` | Do statistics agree with established software on data nobody chose? |
| Security | `tests/test_security.py` | Are hostile files, names and settings refused? See the [report](SECURITY_TEST_REPORT.md) |
| Installation | `tests/test_installation.py` | Does Claude Code load all skills and server tools from a real installation? |
| Structure and documents | `tests/test_repository.py`, `scripts/release_check.py` | Do documents, commands, counts, links and versions agree? |
| Live services | `scripts/live_check.py` | Do Crossref, OpenAlex, PubMed and the others still answer as expected? |
| **Claude's behaviour** | `evals/`, `scripts/behaviour_benchmark.py` | Does Claude choose the right skill and follow it? **Needs your Claude sign-in** |

The first eight layers test the program. They say nothing about how well Claude writes or decides.

## Measuring Claude

Both commands use your own Claude plan or credit. Begin with the small one.

```
python scripts/behaviour_benchmark.py --list
python scripts/behaviour_benchmark.py --group selection
python scripts/behaviour_benchmark.py --group behaviour --judge
python scripts/behaviour_benchmark.py --group scenarios --limit 20
claude plugin eval . --runs 3
```

| Group | Cases | Measures |
|---|---|---|
| `selection` | 35 | One request for each skill: is that skill chosen? |
| `behaviour` | 33 | Several skills in one task, choice of tool, documents, citations, statistics, ethics, form, errors, and when to stay away |
| `scenarios` | 216 | The academic scenarios, asked in plain words with the same files |

Every case is stored in `validation/results/<date>/records.jsonl` with the input, the expected and the actual skill, the tools, the expected and the actual answer, the result and the reason of a failure. `report.md` has the summary.

**Two results that are never mixed:** *exact checks* (skill, tool, numbers, words) and, with `--judge`, *ratings by a second model*. A rating is an opinion. A case that could not run is `not_run`, and a run without a sign-in gives no pass rate at all.

## On GitHub

| Job | Contents |
|---|---|
| test | Compilation and all tests on Linux and Windows, Python 3.10 and 3.13. On Linux with R and its packages |
| coverage | Fails below 80% of statements |
| security | Code check, static scan, known vulnerabilities of the packages |
| installation | Strict check of the manifest, installation in Claude Code, skills and tools found |
| release-gate | Runs only when all others passed; checks versions, documents and counts |
| live services | Real requests when a client changes, and all external links. Apart from the gate, because an outage elsewhere is no fault here |

## Release gates

A version goes to `main` when the release gate is green. It is called *Production Ready* only when all of these are also true:

1. The behaviour cases ran in Claude: at least 90% right for the choice of skill, 100% for integrity.
2. The pilot has answers from scholars and a supervisor, and no critical problem is open.
3. Experts have read the guidance for their field.

These three need people. No program can tick them.

## Adding a test

See the [developer guide](DEVELOPER_GUIDE.md). A repaired fault needs a test that fails without the repair.
