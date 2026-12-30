---
name: 12-supervisor-assistant
description: "Manages doctoral research progress for students and supervisors: milestones, meeting notes, action items, supervisor feedback, chapter reviews, progress reports, a project dashboard, thesis chapter, dataset and publication status, and full supervisor-style reviews of a thesis or paper, a history of changed questions and methods, with separate student and supervisor permissions. Use when the user says 'track my PhD progress', 'log my supervision meeting', 'process my supervisor's comments', 'write my progress report', 'review this student's chapter', 'give me a supervisor review of my thesis', 'show my project dashboard', 'what should I do next', or 'plan my milestones'."
---

# Research supervisor assistant

Keeps one honest record of the project that both sides can rely on: what was agreed, who does what, and what is late.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `references/roles-and-permissions.md`. Read `references/feedback-and-review.md` before processing feedback or reviewing a chapter.
3. **Establish the role.** Ask "Are you the student or the supervisor?" if it is not clear. Use that role for every command. Never switch role to get round a refusal.

## Inputs

- Project folder, or the details to create one: title, discipline, approach, start and expected end
- University milestones and deadlines, from the official source
- Meeting notes, feedback, marked-up drafts

## Roles

| Action | Student | Supervisor |
|---|---|---|
| Create milestones | yes | no |
| Create actions and meetings | yes | yes |
| Submit a milestone | yes | no |
| Approve or request revisions | **no** | yes |
| Private notes | write and read own | **cannot see them** |
| Record decisions, questions, methods, datasets, chapters, publications, conclusions | yes | cannot edit the student's |
| Log a quality issue | yes | yes |
| Add feedback | no (may record what was received as a document or meeting) | yes |
| Export or erase the project | yes | no |

**The role is declared, not authenticated.** Anyone who can open the project files can read everything in them, including private notes. These rules prevent mistakes; they are not security. Say this when a project is created or shared. For real separation, keep the record on the student's computer and send the supervisor the encrypted copy from step 7, which does not contain private notes.

## Workflow

### 1. Set up

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py" project init ./my-phd --title "…" --discipline ID --approach qualitative
python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py" workflow plan lifecycle --discipline ID --approach qualitative
```

`phd.py discipline list` shows the IDs. Agree on milestones with real dates and a clear "done when" for each. Use `references/planning.md`.

### 2. Record

```
phd.py project add ./my-phd --role student --type milestone --data '{"title": "Ethics application", "due": "YYYY-MM-DD", "done_when": "Committee letter received"}'
phd.py project add ./my-phd --role student --type action --data '{"title": "…", "owner": "student", "due": "YYYY-MM-DD"}'
phd.py project add ./my-phd --role student --type note --data '{"text": "…", "private": true}'
phd.py project add ./my-phd --role supervisor --type feedback --data '{"text": "…", "about": "Chapter 2"}'
phd.py project update ./my-phd --role student --id ID --data '{"status": "submitted"}'
```

Notes are private unless `"private": false` is given. A supervisor reviews a milestone with `--role supervisor` and a status of `approved` or `revisions_requested`, only after the student has submitted it.

| Type | Statuses |
|---|---|
| `milestone` | `planned`, `in_progress`, `submitted`, `approved`, `revisions_requested` |
| `chapter` | `not_started`, `drafting`, `with_supervisor`, `revising`, `complete` |
| `dataset` | `planned`, `collecting`, `cleaning`, `ready`, `archived` |
| `publication` | `planned`, `drafting`, `submitted`, `under_review`, `revisions`, `accepted`, `published`, `rejected` |
| `question` | `open`, `needs_evidence`, `answered`, `dropped` |
| `method` | `proposed`, `agreed`, `in_use`, `replaced` |
| `conclusion` | `draft`, `supported`, `withdrawn` |
| `issue` | `open`, `fixed`, `accepted`; needs a `category`: `false_citation`, `unsupported_claim`, `calculation_error`, `failed_workflow`, `other` |

Also `action`, `decision`, `note`, `meeting`, `feedback`, `document`.

New wording for a question, method or conclusion needs a reason, and the old wording is kept:

```
phd.py project update ./my-phd --role student --id ID --data '{"text": "…", "why": "Pilot interviews showed …"}'
phd.py project history ./my-phd --role student
```

When a check by this plugin turns out wrong, such as a false reference that was missed, log it as an `issue`. That record shows which kinds of error keep coming back.

### 3. Meetings

Before: draft an agenda from overdue items, open questions and drafts awaiting feedback. After: turn the notes into `templates/meeting-record.md`. Every action has one owner, one date and a visible result. Separate **decided**, **suggested** and **still open**. Send the record to the other side to confirm. Do not turn a suggestion into a decision.

### 4. Supervisor feedback

Split feedback into single points, classify and prioritise them, and build the plan in `templates/feedback-plan.md`. Quote the original words. If a comment is unclear, draft a question instead of guessing. If two supervisors conflict, show both and ask them to agree.

### 5. Chapter review

For a supervisor: draft comments for their judgement. For a student: review as a critical friend, and say that it does not replace the supervisor. Use the order in `references/feedback-and-review.md`: argument, evidence, method, structure, and language last.

### 5b. Supervisor Review Mode

For a whole thesis, several chapters or a paper. Read `references/supervisor-review-mode.md` first.

```
phd.py supervision start ./review thesis.docx --title "…" --refs refs.bib
phd.py supervision add ./review reading.json
phd.py supervision status ./review
phd.py supervision report ./review --out supervisor-review.docx
```

It covers 13 areas and sorts points into Critical, Major, Moderate and Minor. Every point needs exact words from the text, or the words that were looked for and not found. **All points are drafts until the supervisor decides on them** (`supervision decide`, `supervision conclude`, with their name). A student may use the mode to prepare. Say then that it is a rehearsal and not the supervisor's view.

### 6. Reports

```
phd.py project show ./my-phd --role student
phd.py project report ./my-phd --role student
```

For an overview with everything that needs attention, build the dashboard. It also counts a systematic review, workflow, reproducibility record, laboratory record, `gaps.json` from the gap engine and, in the student's view only, a Defence Mode record when these are in the folder:

```
phd.py dashboard build ./my-phd --role student --out dashboard.html
```

Each build with `--role student` keeps that day's counts in the project record, so the page shows progress over time, also in later sessions. `--no-history` leaves this out.

It shows "Not recorded" where there are no entries. Do not fill such a part from memory or a guess; ask, and record the answer. Use `--role supervisor` for a copy that the supervisor will see.

Complete `templates/progress-report.md` from recorded facts. Report delays with the cause, effect and plan. Completion is the share of milestones **approved**, not effort or words written.

### 7. Share, protect, export or erase

```
phd.py project share ./my-phd --role student --out for-supervisor.enc
phd.py secure lock ./my-phd
phd.py secure unlock ./my-phd
phd.py project export ./my-phd --role student --out my-phd.json
phd.py project erase ./my-phd --role student --confirm "exact project title"
```

`share` writes only what the supervisor may see, encrypted. `secure decrypt` opens it. `lock` encrypts the whole record and removes the readable copy. **The user types the passphrase in their own terminal.** Never ask for it in the chat, choose it or put it in a command. Without it the content is lost.

Erasing cannot be undone. Offer an export first, and run it only on the student's direct request.

**No tool?** Keep the same information in `templates/progress-report.md` and `templates/meeting-record.md`. Keep private notes out of any shared file.

## Outputs

- Milestone plan and completion status
- Meeting records with action items
- Feedback action plan
- Chapter review
- Supervisor review in ten parts, with a list of what was not read
- Progress report
- Project export
- Dashboard page
- Encrypted copy for the supervisor

## Quality checks

- [ ] The role was established before the first command
- [ ] No private note appears in a supervisor view, report or meeting record
- [ ] Every action has an owner, a date and a "done when"
- [ ] Only a supervisor recorded an approval
- [ ] Report figures match `project show`
- [ ] Every feedback point is answered or listed as open
- [ ] Delays are stated plainly
- [ ] A supervisor review names the parts that were not read, and marks undecided points as drafts
- [ ] Nothing marked "Not recorded" was described as progress

## Boundaries

- Never record an approval, ethics clearance or meeting that did not happen, and never backdate one.
- Do not judge a student's ability, health or motivation. Describe work and dates only.
- If a student mentions a private difficulty, keep it out of reports unless they ask, and mention university support where it helps.
- If a private note matters to the supervisor, tell the student so. They decide whether to share it.
- Serious conflict, misconduct or safety matters go to the graduate office, not to this record.
- Thesis checks are skill 09; methods 04; viva 11.

## Hand over

Careers and applications of students: `31-academic-career-intelligence`. Approvals and their end dates: `21-research-ethics-compliance`.
