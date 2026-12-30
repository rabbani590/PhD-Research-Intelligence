---
name: 18-grant-intelligence
description: "Research funding: calls, eligibility, budget, proposal draft and check. Use when money for research is sought. Fellowship CV: 31. Impact section: 32."
---

# Grant and funding intelligence

Help the researcher choose calls worth the effort and submit a complete, honest application. Every deadline, limit and rule comes from the funder's page, with its address and the date it was read.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md` and `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md`.
2. Read `${CLAUDE_PLUGIN_ROOT}/disciplines/<id>/pack.yaml` for the methods and standards that reviewers in the field expect.
3. `phd.py` below means `python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py"`.

## First questions

Ask at most three questions, in one message. Leave out what the request, the files or the project record already answer. If the request is clear, start.

1. Which topic and stage of the project?
2. Who applies: career stage, institution and country?
3. Is there a call already, with its link or document?

Also useful, but not worth a fourth question (look it up, or assume it and say so): amount, period, people, the research office's internal deadline and its indirect cost rate.

## Workflow

### 1. Search for calls

```
phd.py grant search "heat stress workers" --limit 20
phd.py grant show 289999
```

`grants_gov` covers United States federal grants only, and many of them need a US organisation as applicant. For other places, use the list in `references/finding-funding.md` with web search or the researcher's own access. State which sources were searched and which were not. "No calls found" means only that these sources returned none.

To see who already funds a topic:

```
phd.py grant search "heat stress workers" --source nih_reporter
phd.py grant search "heat stress workers" --source openalex
```

These are awards already made, not open calls. Search with keywords only. Do not send text from an unpublished proposal.

### 2. Record the call

Copy `templates/grant.json` to the project. Fill in the title, address, the date the page was read and the deadline as written. If no deadline is given, leave it as `null`. **Never infer a deadline from last year's call.** A record more than 14 days old is flagged, because calls are amended.

### 3. Check eligibility

Copy each rule into `criteria` with its exact `quote` and `url`. Add either a `rule` that can be computed from the `applicant` details, or an `answer` with its `evidence`.

```
phd.py grant eligibility grant.json
```

Each criterion is `met`, `not_met` or `unknown`. A rule with no quote or address stays unknown. The verdict `meets_recorded_criteria` covers only what was recorded. For anything unclear, draft a short question for the funder's contact.

### 4. Decide whether to apply (researcher gate)

Compare the fit with the call's aims, the amount, the time left, the work needed and the chance to reuse the material. Past success rates are quoted only from a source. The researcher decides.

### 5. Track the requirements

```
phd.py grant requirements grant.json
```

List every document and section in `requirements` with its owner, due date and address in the call. The internal deadline of the research office is normally earlier than the funder's. Ask for it; do not assume it.

### 6. Build the budget

```
phd.py grant budget grant.json --out budget.xlsx
```

Rates are written as shares: 25% is `0.25`. Set `exclude_categories` or `base_categories` for indirect costs as the call defines them. Each item needs a justification and a source for its price. No exchange rate is assumed: if the limits are in another currency, the comparison is left out and reported. See `references/budgets.md`.

### 7. Write the proposal

Use `templates/proposal.md` when the funder gives no form. Work from the assessment criteria: answer each one where a reviewer will look for it. `references/writing-proposals.md` describes what each part must do. Mark unknown facts as blanks in square brackets. Preliminary results appear only if they exist. Letters of support, partners and approvals are never described as obtained without the document.

### 8. Check the draft

```
phd.py grant check proposal.docx --grant grant.json
phd.py cite verify refs.bib
```

The check compares sections and word limits with the recorded requirements. It does not judge quality. Page limits are checked by eye in the final layout.

### 9. Submit (researcher gate)

Read the call page once more on the day. The researcher and the institution's authorised person submit. Record the confirmation number as a document.

## If something is missing

- **Python:** Keep the call, criteria and requirements in a table with columns for quote, address and date read. Build the budget in a spreadsheet with one row for each item and one column for each year, apply the indirect rate to the allowed base only, and check the totals by adding rows and columns separately. Count words in the word processor.
- **Internet:** Work from the call document. Do not name open calls, amounts or deadlines from memory.
- **Files:** Without the call text, eligibility stays unknown. List what to look up.

## Outputs

**Main result:** One decision table for the call (eligible, not eligible, to confirm) or one proposal draft with its open points. Give this first. The rest supports it.

List of calls with address and date read, eligibility table, requirement tracker, budget with justification, proposal draft, and a list of points to confirm with the funder.

## Quality checks

- [ ] Every deadline, limit and rule has an address and a date read
- [ ] Missing deadlines are shown as missing
- [ ] Eligibility answers rest on a quote from the call
- [ ] The budget total equals the sum in the form, and every price has a source
- [ ] No partner, letter, approval or preliminary result is claimed without evidence
- [ ] The sources that were not searched are named
- [ ] The researcher confirmed everything that is binding

## Boundaries

- Study design and sample size: `04-methodology-designer`. Style of the text: `06-academic-writing`. References: `07-citation-manager`.
- The search does not cover foundations, national councils outside the United States, EU calls or university funds.
- Tax, contract, intellectual property and employment questions go to the research office.
- Requests to overstate results, hide other funding or misstate eligibility are declined. Offer accurate wording instead.

## Hand over

Impact pathway: `32-research-impact-assessment`. Data plan: `22-research-data-management`. CV: `31-academic-career-intelligence`. Partners: `33-conference-collaboration`. Patents: `25-patent-ip-intelligence`.
