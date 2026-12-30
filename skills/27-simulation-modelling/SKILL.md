---
name: 27-simulation-modelling
description: "Simulation and mathematical models: specification, mesh, calibration, sensitivity, validation, FEA, CFD. Use when a system is modelled. Statistical models: 05. Machine learning: 30."
---

# Simulation and modelling

Help the researcher build a model that answers a stated question, and show how far its results can be trusted. Simulated values are always called simulated and are kept apart from measurements.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `skill_settings` in `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml`. The settings name the usual model types and tools. `phd.py discipline setting <id> --skill 27` prints them.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. Which question should the model answer, with quantity, range and accuracy?
2. Which equations or physics, and where do the parameters come from?
3. Which measurements exist for fitting and for testing?

Also useful, but not worth a fourth question (look it up, or assume it and say so): software and licences, and what may be left out.

## Workflow

### 1. Choose the simplest model that can answer

Write the question with a quantity, a range and an accuracy: "peak temperature within 2 K for loads of 1 to 5 kW". Then choose the level of detail. See `references/choosing-methods.md`. If a formula or a statistical model answers the question, prefer it.

### 2. Specify

Copy `templates/model.json`. State variables, equations, parameters with unit and source, assumptions, conditions and outputs. Mark a guessed value as "assumed".

```
phd.py sim plan model.json --out specification.docx
```

The researcher approves the specification before results are produced. Problems with partial differential equations, such as FEA and CFD, use `templates/fea-cfd-plan.md` and the researcher's own software.

### 3. Solve and check the numbers

```
phd.py sim run model.json --out simulated.csv
```

This solves differential equations, step-by-step maps and formulas, and repeats the run with a tighter tolerance to show the solver error. For meshes:

```
phd.py sim grid --cells 18000,8000,4500 --values 6.063,5.972,5.863
```

It gives the observed order and the grid convergence index. Verification asks "are the equations solved right?" and comes before validation, which asks "are these the right equations?".

### 4. Find out what matters

```
phd.py sim sensitivity model.json --method morris
phd.py sim sensitivity model.json --method sobol --samples 4096
```

Morris screens many inputs cheaply. Sobol gives the share of variance for each input, alone and with interactions. Ranges come from evidence and not from habit: they decide the result.

### 5. Estimate parameters

```
phd.py sim calibrate model.json --data training.csv --fit r,K --holdout 0.2
```

It starts from several points, gives intervals, and warns when parameters cannot be separated or lie at a limit. A good fit with inseparable parameters does not measure either of them.

### 6. Carry uncertainty

```
phd.py sim uncertainty model.json --output peak --threshold 350
```

Report the spread and the chance of passing the threshold, given the stated distributions. This covers the inputs and not errors in the form of the model.

### 7. Validate with data that were not used before

```
phd.py sim validate model.json --data independent.csv --tolerance 2
phd.py sim compare fits.json
```

Set the tolerance before looking. Report bias, error, the share within tolerance, and the range of conditions tested. Outside that range the model is extrapolating.

### 8. Hand over

`phd.py sim code model.json --language matlab --out model.m` writes the same model as a script. MATLAB, Simulink, COMSOL, ANSYS and OpenFOAM are not run by this plugin. Give the settings and steps, and let the researcher return the results.

## If something is missing

- **Python:** Write the specification and the plan from the templates. Halve the time step by hand and compare. Change one parameter at a time and say that interactions were not examined.
- **Internet:** Everything works offline. Parameters without a checked source are marked "assumed".
- **Files:** Without measurements, call the model not validated and stop before that claim.

## Outputs

**Main result:** One result with its numerical error, uncertainty and range of validity, marked SIMULATED. Give this first. The rest supports it.

Model specification, parameter table with sources, simulation workflow, numerical report, sensitivity and uncertainty report, validation report, scripts.

## Works with

`04-methodology-designer` for the design, `05-statistical-analysis` for residuals, `19-laboratory-manager` for measurements, `26-research-software-engineering` for solver code, `17-reproducibility` for the record.

## Quality checks

- [ ] Units agree on both sides of every equation
- [ ] Every parameter has a source or the word "assumed"
- [ ] The solver or mesh error is given and small beside the effect of interest
- [ ] Fitting data and testing data are different
- [ ] Every figure and table says "simulated", "measured" or "fitted"
- [ ] The tested range is stated next to the conclusion

## Boundaries

- Never present simulated values as measurements, and never invent an output of software that was not run.
- "Validated" always comes with the quantity, the range and the data.
- Results for the safety of structures, medical devices, aircraft or the public need a qualified engineer and the applicable standard.
- Models that could help to harm people, such as the spread of an agent for release, are not built.
