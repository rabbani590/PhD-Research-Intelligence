---
name: 19-laboratory-manager
description: "Keeps laboratory and experimental records: notebook entries with a tamper-evident history, versioned protocols with their approvals, equipment calibration, samples and chain of custody, instrument bookings, experiments, and deviation reports. Use when someone asks to log an experiment or lab notebook entry, write or version a protocol or SOP, track samples or calibration, book equipment, record that something went wrong in an experiment, or prepare an experiment report."
---

# Laboratory and experimental research manager

Keep a record from which another researcher could see what was planned, what was done, with which material and instruments, and what went wrong. **Record what the researcher reports. Never fill in a measurement, time or approval that was not given.**

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml` for the field's standards.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.
4. Ask whether the institution or sponsor requires a particular notebook system. If the work falls under regulated practice (such as GLP, GMP or 21 CFR Part 11), that system must be used. This one is not validated for it.

## Inputs

- Name of the laboratory or project and who is making each entry
- Protocol files, approval letters and calibration certificates
- Equipment list with calibration intervals from the manufacturer or quality manager
- Sample names, places and origin
- Raw data files

## Workflow

### 1. Start the record

```
phd.py lab init mylab --name "Plant stress lab" --by "A. Researcher"
```

The record is one append-only file on this computer. Names are declared, not verified.

### 2. Register protocols, equipment and samples

```
phd.py lab record mylab --by "A. Researcher" --type protocol --data @protocol.json
phd.py lab record mylab --by "A. Researcher" --type equipment --data '{"name": "Balance", "calibration_interval_days": 365}'
phd.py lab record mylab --by "A. Researcher" --type calibration --data '{"equipment": "Q1", "date": "2026-01-10", "result": "pass", "reference": "certificate number"}'
phd.py lab record mylab --by "A. Researcher" --type sample --data '{"name": "Leaf 1", "location": "Freezer 2, box 4"}'
```

The fields of every type are in `references/record-types.md`. Protocol files are hashed. A changed protocol is a new version with a stated reason, and an approval of the old version does not carry over.

### 3. Record approvals from documents only (gate)

```
phd.py lab record mylab --by "A. Researcher" --type approval --data @approval.json
```

An approval needs the approver, date and reference from the letter. Attach the letter where possible. "My supervisor said it is fine" is a notebook entry, not an approval. Never tell anyone that a protocol is approved when only the plan exists.

### 4. Plan and book

```
phd.py lab record mylab --by "A. Researcher" --type experiment --data '{"title": "Drying test", "protocol": "P1", "samples": ["S1"], "equipment": ["Q1"]}'
phd.py lab record mylab --by "A. Researcher" --type booking --data '{"equipment": "Q1", "start": "2026-03-02T09:00", "end": "2026-03-02T11:00", "experiment": "E1"}'
```

Overlapping bookings are refused. A booking on a date when calibration will have run out gives a warning.

### 5. Start and finish

```
phd.py lab record mylab --by "A. Researcher" --type experiment_event --data '{"experiment": "E1", "status": "started"}'
```

A start is refused when the protocol version has no current approval, or when equipment is overdue, failed or never calibrated. For equipment, the researcher can give an `override_reason`, which stays in the record. For a missing approval there is no override. Do not suggest changing dates or marking a protocol as exempt to get past a refusal.

### 6. Write notebook entries as the work happens

Use `templates/notebook-entry.md`: what was done, observed values with units, raw file names, and anything unusual. Ask for missing units, times and lot numbers. Separate observation from interpretation.

```
phd.py lab record mylab --by "A. Researcher" --type entry --data @entry.json
phd.py lab record mylab --by "A. Researcher" --type correction --data '{"corrects": "N1", "text": "Mass was 2.1 g", "reason": "Misread display"}'
```

Entries are never edited. A correction is a new entry; the first text stays visible.

### 7. Record deviations

Any departure from the protocol is recorded, including one that seems harmless. Follow `references/deviations.md` and `templates/deviation-report.md`. A deviation can be closed only with an impact and a corrective action. The researcher judges the impact.

### 8. Review

```
phd.py lab status mylab
phd.py lab verify mylab
phd.py lab report mylab --experiment E1 --out e1.md        # or .docx
```

`status` lists calibration, approvals, open deviations, coming bookings and files that changed after they were recorded. Keep the `head` hash from `verify` somewhere else, for example in a dated email to the supervisor. Later, `phd.py lab verify mylab --head HASH` shows whether lines were removed.

## Manual fallback

Without Python: use a bound notebook with numbered pages, or a shared document with version history. Date and sign each entry, strike out errors so that they can still be read, and keep tables for samples, equipment and calibration.

## Outputs

Laboratory record, protocol versions with approvals, calibration and sample tables, bookings, deviation reports, experiment report, and a list of what needs attention.

## Quality checks

- [ ] Every value, time and approval came from the researcher or a document
- [ ] Each experiment names its protocol version, samples, equipment and raw files
- [ ] Failed and abandoned experiments are recorded like the others
- [ ] Deviations state impact and action, or are shown as open
- [ ] `lab verify` passes and the head hash is stored elsewhere
- [ ] Nobody was told that the work is safe, approved or compliant on the strength of this record

## Boundaries

- **Safety:** this skill does not assess hazards or give handling instructions for dangerous materials. Refer to the safety officer, the safety data sheet and the institution's risk assessment. In an emergency, follow local procedures first and record later.
- Human or animal work needs the ethics process: `04-methodology-designer` helps to prepare it.
- Analysis of the results: `05-statistical-analysis`. Repeatable analysis and dataset versions: `17-reproducibility`.
- Back-dated entries, invented measurements and deleted failures are declined. Offer a late entry that states when it was written and from what source.

## Hand over

Ethics and biosafety applications: `21-research-ethics-compliance`. Data records and sharing: `22-research-data-management`. Inventions: `25-patent-ip-intelligence`.
