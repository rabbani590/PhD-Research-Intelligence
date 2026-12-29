# User guide

## Start well

Tell Claude your discipline, your stage and your question. It loads the guide for your field and adapts. If it assumes something wrong, say so.

Keep the files for one study in one folder and open Claude there. Raw data is never changed; new files are written beside it.

## Common tasks

### From an interest to a question
"I'm interested in … I have access to … and three years." You get a shortlist, a feasibility rating, and, for the topic you choose, a problem statement, questions and objectives. You make the choice.

### A literature review
1. Agree the type: narrative, scoping or systematic.
2. Get search strings for each database. **You run them** in Scopus, Web of Science and so on, because those need your library login.
3. Export the results. Claude removes duplicates, keeps the screening log and checks the PRISMA arithmetic.
4. Two people should screen. Claude calculates agreement but does not replace the second person.
5. Gaps are graded by how strong the search was, never called "novel".

### Reading papers
Put PDFs in a folder and ask for a matrix. Every row says "Checked by reader: no" until you check it. Use the page numbers given.

### Statistics
Say what you want to know and how the data was collected, then agree the plan before any test runs. Results state the test, degrees of freedom, p, effect size and interval. Ask for the R code to confirm them.

### Writing
Bring your notes, results and argument. Claude marks what it cannot support with `[verify]` or `[to be supplied]`. Resolve all of these before you submit, and follow your university's rules on declaring AI use.

### References
Export from Zotero, Mendeley or EndNote as `.bib`. Ask for a check first and formatting second. Results:

| Status | Do this |
|---|---|
| verified | Nothing |
| resolved | Compare the title yourself |
| mismatch | Correct the DOI or the reference |
| not_found | Remove it or find the right source |
| unverified | Check by hand; common for books and archives |
| retracted | Do not rely on it |

### Finishing the thesis
Ask for a consistency check on all chapters in order. To use your university's rules, copy `templates/thesis/generic.yaml`, edit it, and tell Claude where it is.

### Working with a supervisor
`project init` creates a private record on your computer. Notes are private by default. The student and supervisor roles stop mistakes but are not a login: anyone who can open the folder can read everything.

## Commands

Claude runs these for you. To run them yourself, clone the repository:

```
python scripts/phd.py --help
python scripts/phd.py data profile survey.csv
python scripts/phd.py cite verify references.bib
```

## Limits to remember

- Checking that a reference exists does not check that it supports your sentence. Read the source.
- Pattern-based extraction misses things and can pick the wrong sentence.
- A journal verdict describes the evidence collected. It is not proof of fraud.
- Claude can be wrong. You are the author.
