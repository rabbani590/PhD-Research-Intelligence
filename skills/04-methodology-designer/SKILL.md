---
name: 04-methodology-designer
description: "Designs a study: approach, method, sampling, sample size, variables. Use when a method is chosen or defended before data exist. Running tests: 05. Ethics: 21. Survey items: 23."
---

# Research methodology designer

Design a study that can answer the question, that the researcher can carry out, and that they can defend.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml` and `guide.md`. The pack decides which methods and quality criteria are normal in the field.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. What is the research question, in its exact words?
2. Which people, sites, data or equipment can you really reach?
3. How much time and money is there?

Also useful, but not worth a fourth question (look it up, or assume it and say so): discipline, skills, ethics limits and rules of the supervisor. If there is no question yet, use `01-topic-discovery` first.

## Workflow

### 1. Read what the question demands

| The question asks | It needs | Not enough |
|---|---|---|
| How much, how many, how common | A representative sample or census | A convenience sample presented as the population |
| Does X change Y | Random allocation, or a design that rules out other explanations | A correlation |
| How are X and Y related | Measured variables and planned adjustment | Several stories |
| How do people experience or do X | Rich accounts or observation | Closed questionnaires |
| Does system M perform better | Fair baselines, held-out tests, repeated runs | One run on one dataset |
| How would the system behave if | A model that is verified and validated | An uncalibrated simulation |
| Is it true under assumptions A | A proof or counterexample | Examples |
| What does this text or event mean | Close work with sources in context | Counting words, on its own |

### 2. Choose the approach and check the fit

Approach is one of `quantitative`, `qualitative`, `mixed`, `experimental`, `computational`, `theoretical`, `interpretive`.

```
phd.py discipline fit --discipline ID --approach A --method "METHOD"
phd.py workflow plan lifecycle --discipline ID --approach A
```

Offer two feasible designs with their trade-offs and recommend one. If a supervisor demands a method that cannot answer the question, explain the mismatch and suggest how to raise it. See `references/design-selection.md`.

### 3. State the framework

- **Quantitative or experimental:** conceptual model with independent, dependent, mediating, moderating and confounding variables; an operational definition and unit for each. Mediators are not controls.
- **Qualitative or interpretive:** sensitising concepts, theoretical lens and the researcher's position. Do not turn concepts into variables.
- **Computational:** task, inputs, outputs, assumptions, claims to be tested, and what would refute each claim.
- **Theoretical:** definitions, assumptions, the claim, the proof strategy and known limits.

Write hypotheses only for designs that test predictions. Otherwise state the guiding questions and say why hypotheses do not fit.

### 4. Sampling and size

Define the target population, the accessible population, the unit of analysis and the recruitment route. Then justify size in the way that suits the approach (`references/sampling-and-size.md`):

```
phd.py stats power --design t_independent --effect 0.5 --alpha 0.05 --power 0.8
phd.py stats power --design anova --effect 0.25 --groups 3
phd.py stats power --design survey_proportion --margin 0.05
```

Other designs: `t_paired`, `correlation`. Clustered, longitudinal, survival, non-inferiority and structural equation designs need simulation or a statistician; say so instead of using a t-test formula.

**Never supply an effect size as if it were known.** Ask for its source: a meta-analysis, a cited study or the smallest effect worth detecting. **Never run a power calculation for a qualitative study.** Use information power, or saturation where the method supports it.

### 5. Data collection

For each instrument or source: what it captures, evidence of validity for this group (or a pilot plan), who collects, when, how missing data are limited, and storage. For questionnaires, link every item to a construct and a question. For interviews, draft open and non-leading prompts. For experiments, specify randomisation, blinding, controls and stopping rules. For archives, specify collections, access and selection.

### 6. Analysis and evaluation

Write the analysis plan now, before data: primary outcome, exact test or analytic procedure, handling of missing data, planned subgroups, what counts as support and what does not. Label everything else exploratory. For computational work use `references/computational-and-simulation.md`.

### 7. Ethics

Work through `templates/ethics-checklist.md`: consent, vulnerability, power relations, risk, privacy, data storage and sharing, animals, dual use, community or indigenous data rights, AI tools. Flag which approvals are probably needed; the local committee decides. **Never write that approval was granted.** Use `[ethics approval no. - to be supplied]`. No recruitment or data collection before approval or a written exemption.

### 8. Threats and fallbacks

Name the three most serious threats *for this study*, how each will be reduced and what remains. Give a fallback if access or recruitment fails, with the date on which it will be used.

### 9. Confirm (researcher gate)

Show the protocol and the open decisions. The researcher, with the supervisor, approves the design. Suggest preregistration for confirmatory studies.

## Evidence record

Record why the design, the sampling and the size were chosen, as `assumption` or `evidence`. A changed choice is a revision with its reason, so the history of the method stays visible. How it works: `${CLAUDE_PLUGIN_ROOT}/core/evidence-record.md`.

## If something is missing

- **Python:** Give the formula or the G*Power or R steps for the sample size, and say that it was not computed here.
- **Internet:** The design work needs no internet. Mark an effect size or instrument without a checked source as `[source needed]`.
- **Files:** No files are needed. With only a rough question, say which parts of the design depend on its final wording.

## Outputs

**Main result:** One methodology protocol (`templates/methodology-protocol.md`) that recommends a design and says why the alternative was left. Give this first. The rest supports it.

`templates/methodology-protocol.md`, completed, with the framework, sampling and size justification, instruments, analysis plan, quality criteria, threats and ethics checklist. See `examples/worked-example.md`.

## Quality checks

- [ ] Every research question has evidence, a collection method and an analysis
- [ ] The design can support the verbs in the question ("effect", "experience", "prove")
- [ ] The size argument belongs to the approach, and its inputs have a source
- [ ] The unit of analysis matches the unit of randomisation or sampling
- [ ] Quality criteria come from the right tradition
- [ ] Confirmatory and exploratory analyses are separate
- [ ] Ethics needs are listed and no approval is claimed without evidence
- [ ] The timeline includes approval, piloting and slack

## Boundaries

- Running tests: `05-statistical-analysis`. Review protocols: `02-literature-review`. Writing the chapter: `06-academic-writing` or `09-thesis-development`.
- Clinical trials, animal work and hazardous experiments need qualified local review. This skill prepares drafts only.

## Hand over

Ethics application and consent: `21-research-ethics-compliance`. Questionnaires: `23-survey-questionnaire-designer`. Data plan: `22-research-data-management`. Simulation: `27-simulation-modelling`. Spatial designs: `29-gis-geospatial`.
