---
name: 07-citation-manager
description: "Verifies, formats and audits academic references. Checks DOIs against registries, finds duplicates and missing references, matches in-text citations with the reference list, and formats APA 7, IEEE, Harvard, MLA, Chicago and Vancouver. Use when the user says 'check my references', 'is this DOI real', 'format my bibliography', 'convert to IEEE', 'find missing citations', 'clean my BibTeX', or asks whether a citation is genuine."
---

# Citation and reference intelligence

A reference is safe to submit when it exists, its details are right, it is cited in the text, and the source supports the sentence. Tools can check the first three. A person must check the fourth.

## Before you start

1. Read `${CLAUDE_PLUGIN_ROOT}/core/principles.md`, `${CLAUDE_PLUGIN_ROOT}/core/academic-integrity.md` and `${CLAUDE_PLUGIN_ROOT}/core/citation-validation.md`. The statuses in the last file are the only ones to use.
2. Read `references/verification-guide.md` before verifying, and `references/style-guide.md` before formatting.
3. If the discipline is known, look at its pack in `${CLAUDE_PLUGIN_ROOT}/disciplines/`: archives, statutes, standards, datasets and preprints have different norms.

Never complete a missing field from memory. Leave it blank and mark it `[verify]`.

## Inputs

| Input | Needed for |
|---|---|
| Reference list (`.bib`, `.json`, or pasted text) | Every task |
| The document (`.docx`, `.md`, `.pdf`) | Matching citations with the list |
| Style **and** the institution's or journal's variant | Formatting |
| Where the references came from | Judging risk: AI-suggested lists need every item checked |

If the user pastes plain text, convert it into records (`${CLAUDE_PLUGIN_ROOT}/schemas/reference.schema.json`) and show the parsed records before going on. Parsing errors look like citation errors later.

## Workflow

### 1. Parse and find duplicates

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py" cite dupes refs.bib
```

Same DOI: merge. Similar title and year: show both and ask. A preprint and its published version, a conference paper and its journal extension, or two editions are **different works**. The researcher chooses which was actually read.

### 2. Verify

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py" cite verify refs.bib
python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py" cite doi 10.xxxx/yyyy --title "…" --year 2021 --author Surname
```

Sort the result by status:

- `verified`: keep.
- `mismatch`: show the registry record beside the user's. Decide whether it is a typing error (fix the field) or a wrong DOI (find the right work). Do not overwrite silently.
- `not_found`: check the DOI for copying errors, then search by title. If nothing matches, tell the user that the reference may not exist and must not be used.
- `retracted`: stop and tell the user first, before anything else in the report.
- `unverified`: say why (offline, no identifier, service failure) and list the manual check.

**No tools or network?** Give the user a table of references with the exact check for each, following `references/verification-guide.md`. Say that nothing was verified.

### 3. Match citations with the list

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py" cite check thesis.docx --refs refs.bib
```

Report both directions: cited but not listed, and listed but not cited. Also look for: year differences between text and list, `et al.` used inconsistently, ambiguous same-author same-year works needing a/b, secondary citations ("cited in"), and quotations without a page.

By hand: list each in-text citation in order, tick it against the list, then reverse.

### 4. Check that sources support claims

For each important claim, ask for the passage or read the supplied file. Classify: supports, partly supports, does not support, not checked. Watch for a review cited in place of the original study, an abstract cited for a detail, and a source cited for the opposite of its finding.

### 5. Format

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/phd.py" cite format refs.bib --style apa
```

Styles: `apa`, `ieee`, `harvard`, `mla`, `chicago`, `vancouver`. "Harvard" has no single authority, so ask for the university's guide. Check the output for title capitals (the tool keeps the capitals it was given), organisation authors, non-Western names, and missing fields.

### 6. Researcher gate

Present proposed removals, merges and corrections as a table. Change the list only after the researcher agrees.

## Evidence record

Checking a DOI shows that a paper exists. Whether it says what the sentence says is a second question: `evidence check` looks for the quotation, and a person confirms the reading. How it works: `${CLAUDE_PLUGIN_ROOT}/core/evidence-record.md`.

## Outputs

- Reference audit (`templates/reference-audit.md`)
- Corrected bibliography, with a list of what changed
- Missing and uncited reference lists
- Manual-check list for unverified items

## Quality checks

- [ ] Every reference has exactly one status, and the counts add up to the total
- [ ] No reference is `verified` unless a registry or catalogue record was seen in this session
- [ ] A network failure is reported as `unverified`, never `not_found`
- [ ] No field was filled from memory
- [ ] Every correction shows the old value, new value and source
- [ ] Retractions appear at the top
- [ ] The report says whether claim support was checked, and for which citations

## Boundaries

- Requests for "references to support this sentence" become a search (skill 02): report what the literature says, even if it disagrees.
- Do not add citations to works nobody on the project has read.
- Do not add or remove citations to raise anyone's citation count.
- Hand over to skill 03 to read a source, 09 for thesis-wide consistency, 10 for a journal's reference rules.

## Hand over

Citation counts and networks: `28-bibliometric-analysis`. Reference lists in translated texts: `34-academic-translation`.
