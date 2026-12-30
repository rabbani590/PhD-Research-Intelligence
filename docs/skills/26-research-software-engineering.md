# 26 Research software engineering

Review, test, measure and organise research code.

| | |
|---|---|
| You give | A script or project in Python, R, MATLAB, C, C++ or Java. |
| You get | Findings with line numbers (seeds, absolute paths, secrets, unsafe loading, missing tests), real test results, timings with intervals and growth, and a small tested project to start from. |
| Built-in checks | `software inspect` never runs code. `software test` reports what the test program returned, and says so when there were no tests or no build. |
| Limits | Reading finds patterns and not every fault. Times hold for one computer. Running code happens only from the command line and without isolation, so run only code that you trust. |

## Commands

| Command | Does |
|---|---|
| `phd.py software inspect` | Read code and list problems, without running it |
| `phd.py software test` | Run the project's tests and record the real result |
| `phd.py software bench` | Time commands and compare them |
| `phd.py software times` | Analyse recorded times |
| `phd.py software new` | Create a small tested project |

Options: `python scripts/phd.py software COMMAND --help`. Server tools: `analyse_research_software`, `benchmark_research_algorithm`.

## Files

- [Instructions](../../skills/26-research-software-engineering/SKILL.md)
- [Review guide](../../skills/26-research-software-engineering/references/review-guide.md)
- [Testing science](../../skills/26-research-software-engineering/references/testing-science.md)
- Template: [code-review.md](../../skills/26-research-software-engineering/templates/code-review.md)
- Template: [readme.md](../../skills/26-research-software-engineering/templates/readme.md)
- [Worked example](../../skills/26-research-software-engineering/examples/worked-example.md)

## Tests

[software.yaml](../../tests/benchmarks/software.yaml), [test_patents_software_simulation.py](../../tests/test_patents_software_simulation.py).
