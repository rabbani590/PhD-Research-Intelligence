# 27 Simulation and modelling

Build, check and use mathematical models.

| | |
|---|---|
| You give | Equations, parameters with sources, starting values, and measurements for calibration and validation. |
| You get | Solutions with a check of the solver error, Sobol or Morris sensitivity, uncertainty bands, calibration with intervals and correlation of parameters, validation on separate data, model comparison, the grid convergence index, and scripts for Python, MATLAB and R. |
| Built-in checks | Equations are parsed as arithmetic, so a model file cannot run code. A run stops after 120 seconds or when values are no longer finite. Results are marked as simulated. |
| Limits | Ordinary differential equations, maps and formulas are solved here. Finite element and CFD work is planned and checked, but runs in your own program. |

## Commands

| Command | Does |
|---|---|
| `phd.py sim plan` | Write the model specification |
| `phd.py sim run` | Solve the model and check the solver error |
| `phd.py sim sensitivity` | Which inputs matter |
| `phd.py sim uncertainty` | Spread of the result from uncertain inputs |
| `phd.py sim calibrate` | Fit parameters to measurements |
| `phd.py sim validate` | Compare the model with independent measurements |
| `phd.py sim compare` | Rank fitted models |
| `phd.py sim grid` | Grid convergence index from three meshes |
| `phd.py sim code` | Write the model as a Python, MATLAB or R script |

Options: `python scripts/phd.py sim COMMAND --help`. Server tool: `run_simulation_workflow`.

## Files

- [Instructions](../../skills/27-simulation-modelling/SKILL.md)
- [Choosing methods](../../skills/27-simulation-modelling/references/choosing-methods.md)
- [Trust in models](../../skills/27-simulation-modelling/references/trust-in-models.md)
- Template: [fea-cfd-plan.md](../../skills/27-simulation-modelling/templates/fea-cfd-plan.md)
- Template: [model.json](../../skills/27-simulation-modelling/templates/model.json)
- [Worked example](../../skills/27-simulation-modelling/examples/worked-example.md)

## Tests

[simulation.yaml](../../tests/benchmarks/simulation.yaml), [test_patents_software_simulation.py](../../tests/test_patents_software_simulation.py).
