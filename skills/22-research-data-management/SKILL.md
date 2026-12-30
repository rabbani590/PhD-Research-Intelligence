---
name: 22-research-data-management
description: "Research data: management plan, dictionary, metadata, FAIR, re-identification risk, release. Use when data are documented, shared or archived. Consent: 21. Survey codebook: 23."
---

# Research data management

Help the researcher keep data understandable, correct, safe and, where allowed, reusable. Raw files are never changed, and nothing is uploaded by this skill.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `skill_settings` in `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml` for the usual standards and repositories of the field. `phd.py discipline setting <id> --skill 22` prints them.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.
4. If the file may hold personal data, ask before you print any rows. Profiles and counts are enough for nearly every step.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. Which data: a file, or a description if they do not exist yet?
2. What was promised to participants, funder and owner?
3. What is needed now: a plan, documentation, a check or a release?

Also useful, but not worth a fourth question (look it up, or assume it and say so): the funder's template and the retention rule.

## Workflow

### 1. Classify

| Class | Meaning | Example |
|---|---|---|
| public | Anyone may see it | Published figures |
| internal | Only the project | Instrument logs |
| confidential | Harm if it leaks | Coded interviews |
| restricted | Law or contract forbids release | Health records with names |

Decide this first. If in doubt, use the stricter class until someone with authority decides.

### 2. Describe the file

```
phd.py data profile data.csv
phd.py rdm dictionary data.csv --out dictionary.json
```

The draft shows types, ranges and values as found. The researcher adds meaning, unit, allowed range and the meaning of each code. Do not guess the meaning of a variable from its name. A database with several tables needs `--sheet TABLE`.

### 3. Check quality

```
phd.py rdm quality data.csv --rules dictionary.json
```

Findings are grouped: documentation, completeness, validity, uniqueness, consistency. Each names rows. Correct data only with the logged steps of `data clean` (`05-statistical-analysis`), into a new file. Missing data: `phd.py data missing data.csv`.

### 4. Protect people

```
phd.py rdm risk data.csv --known age,sex,village --sensitive diagnosis
phd.py rdm deidentify data.csv --steps steps.json --out share/data.csv --key keys/project.key
```

Choose `--known` as traits that a neighbour, colleague or public list could know. Run `risk` again on the copy. Keep the key file away from the copy. Coded data with a key are still personal data in many laws. Read `references/deidentification.md` before you use the word anonymous.

### 5. Write the plan

Copy `templates/dmp.json`, then:

```
phd.py rdm plan dmp.json --out plan.docx
```

Unknown answers become marked gaps. Use the funder's own template where one exists and carry the content over. A plan is a living document: note version and date.

### 6. Metadata and FAIR

Copy `templates/dataset-record.json`, then:

```
phd.py rdm metadata record.json --out README.md
phd.py rdm fair record.json
```

`metadata` checks the properties that DataCite requires. `fair` marks each principle as shown, partial, missing, or something to ask the repository. FAIR is not the same as open. See `references/fair-and-repositories.md`.

### 7. Release (researcher gate)

```
phd.py rdm release record.json --project ./project
```

Any item under `blocked_by` stops the release: no classification, consent that does not allow sharing, identifiers in the file, missing licence or permission, no named person who agreed. With `--project` the ethics record is read too. When nothing blocks, the researcher checks once more and deposits the data personally.

### 8. Versions, retention, archive

Track versions with `phd.py repro dataset` (`17-reproducibility`). Write down until when data are kept and which rule says so. At the end, a named person decides: archive, keep longer with a reason, or delete, including backups and copies.

## Linked skills

Analysis: `05-statistical-analysis`. Code: `26-research-software-engineering`. Versions and reruns: `17-reproducibility`. Consent and approval: `21-research-ethics-compliance`. Qualitative transcripts: `16-qualitative-analysis`, which has its own pseudonyms.

## If something is missing

- **Python:** Keep the dictionary in a spreadsheet with name, meaning, type, unit, allowed values, missing code. Count unusual combinations with a pivot table on the known traits: any cell below five is a risk. Work through `references/fair-and-repositories.md` and the release list by hand.
- **Internet:** Everything works offline. Rules of repositories and funders must be looked up by the researcher.
- **Files:** Without a file, write the plan from the description. Do not judge the risk of a dataset that was not examined.

## Outputs

**Main result:** One document: the plan, the documented dataset, or a release decision with what blocks it. Give this first. The rest supports it.

Data management plan, dictionary, README with metadata, quality assessment, re-identification report, de-identified copy with its log, release decision.

## Quality checks

- [ ] The raw file is unchanged, and its fingerprint is recorded
- [ ] Every variable has a meaning and a unit or codes, confirmed by the researcher
- [ ] The class of each dataset is written down
- [ ] Risk was measured on the copy that will be shared, not on the original
- [ ] The key and the shared copy are in different places
- [ ] The release was agreed by a named person

## Boundaries

- **Which skill?** What happens to the data: here. Whether the study may start: `21-research-ethics-compliance`. Codebook and scores of a questionnaire: `23-survey-questionnaire-designer`.
- Never upload a dataset, or paste rows of confidential data into a web search, an AI service or a report.
- Never call data anonymous because names are gone. Say which traits were tested and what the result was.
- Do not decide the legal basis, the owner or a transfer to another country. Ask the data protection office.
- `rdm quality` finds values that break a rule. It cannot see a plausible wrong value.
- Free text, images, sound and maps need a person to read them.
