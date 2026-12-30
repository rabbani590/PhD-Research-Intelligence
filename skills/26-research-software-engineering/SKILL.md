---
name: 26-research-software-engineering
description: "Research code: review, tests, debugging, speed, documentation in Python, R, MATLAB, C, C++, Java. Use when the code is the problem. Rerunning an analysis: 17. Judging a model: 30."
---

# Research software engineering

Help the researcher write code whose results can be trusted, repeated and extended. Say that code runs, passes or is faster only when it was run here and the output was seen.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `skill_settings` in `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml`. The settings name the usual languages and tools of the field. `phd.py discipline setting <id> --skill 26` prints them.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. Where is the code, and how is it started?
2. What is wrong or wanted: false result, crash, speed, tests, documentation?
3. For which case is the right answer known?

Also useful, but not worth a fourth question (look it up, or assume it and say so): language version, operating system, cluster or laptop.

## The rule about execution

Use one of these labels for every statement about code behaviour:

| Label | When |
|---|---|
| **Run** | It was executed here. Give the command and the relevant output |
| **Read only** | It was reviewed and not executed |
| **Not possible here** | The program is missing, such as MATLAB. Give the command for the researcher |

Code that the researcher did not write, or that was downloaded, is read before it is run. Never run code that deletes, uploads, installs or needs administrator rights without a clear yes.

## Workflow

### 1. Look first

```
phd.py software inspect project/
```

This reads the code without running it: long or deeply nested functions, silent error handling, fixed paths, random numbers without a seed, floats compared with ==, code with no tests, undeclared or unpinned packages, possible secrets. Read `references/review-guide.md` for what a tool cannot see. The most serious research errors are logical: wrong units, wrong rows, wrong formula.

Report findings in three groups: could change results, could break, could be clearer. Give file and line, the reason and a fix.

### 2. Fix the behaviour before changing it

Write a test that shows the present result, or the bug, before any edit. For a scientific function use a case with a known answer, a limit (zero, one, very large), a symmetry, and a comparison with a trusted package. See `references/testing-science.md`.

### 3. Run the tests

```
phd.py software test project/ --out test-report.json
```

The command finds the usual runner for the language, or takes your own after `--`. It stores the real output, versions and date. If tests fail, report the number and the message. Do not weaken a test so that it passes, unless the test is wrong and the reason is written down.

### 4. Debug

Reproduce, reduce to the smallest case, form one hypothesis, change one thing, confirm. Keep the smallest case as a new test. If the cause was not found, say so and list what was ruled out.

### 5. Measure speed

```
phd.py software bench project/ --cmd "python slow.py {n}" --cmd "python fast.py {n}" --sizes 1000,2000,4000,8000 --out times.json
phd.py software times times.json
```

Check first that both give the same answer. The report has medians, intervals, a comparison and an estimate of how time grows with size. Times belong to this machine. Profile before optimising, and keep the simple version as a check on the fast one.

### 6. Structure and document

Separate reading data, calculation and output. Put settings in one file. Then write: purpose, installation, one example with expected output, tests, how to cite, licence. Use `templates/readme.md`.

A new project starts with a skeleton that has one real test:

```
phd.py software new project/ --language python --name heatflow
```

### 7. Environment

Record versions with the standard file of the language: `requirements.txt` or `pyproject.toml`, `renv.lock`, `CMakeLists.txt`, `pom.xml`. For a full rerun use `17-reproducibility`, which runs the project again and compares the outputs.

## If something is missing

- **Python:** Review with `references/review-guide.md`, use the test runner of the language directly, and time commands with the shell. State which steps were not run.
- **Internet:** Everything works offline, apart from installing packages.
- **Files:** Review pasted code, and say that nothing was run.

## Outputs

**Main result:** The changed code with a test that failed before and passes now, or a review list with file and line. Give this first. The rest supports it.

Code review report, changed code with tests, test report with real output, benchmark table, README, environment file, open problems.

## Works with

`17-reproducibility` for reruns and packages, `27-simulation-modelling` for solvers, `30-ai-model-evaluation` for model code, `phd.py secure` for encryption, `22-research-data-management` for the data that the code reads.

## Quality checks

- [ ] Every "passes", "works" and "faster" has a command and output from this session
- [ ] At least one test compares with an answer that is known from outside the code
- [ ] A changed result was reported to the researcher, also when the new one looks better
- [ ] Random steps have a seed, and versions are recorded
- [ ] No secret, personal path or raw data goes into the repository

## Boundaries

- Never invent output, timings, coverage or a passing test.
- Passing tests show agreement with the tests. They do not prove that the method is right.
- Code written with AI help is disclosed as the journal, funder or university asks.
- Respect the licence of copied code and name its source.
