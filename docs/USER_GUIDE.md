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
5. Gaps are graded by the evidence and searches behind them, and never called "novel".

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

### A systematic review with two screeners
Export from each database as RIS, PubMed, BibTeX or Web of Science text. Claude imports the files, removes duplicates and gives each reviewer their own list. Reviewers do not see each other's decisions until both have finished. Disagreements are settled by a named person, and the PRISMA counts come from the recorded decisions.

### A research gap
Ask for contradictions and gaps in a folder of papers. First you correct the draft coding. Then each candidate comes with papers, pages, contrary evidence, a confidence level and the further search that would test it.

### Interviews
Replace names first with a map that you supply. You define the codes; Claude can suggest codes, which count only after you accept them. Every theme leads back to exact words in a transcript.

### An analysis that others can repeat
Record the dataset and run your script through `repro run`. Later, `repro check` runs it again and compares the outputs. It runs your script on your computer, so use it only for scripts you trust.

### Your dashboard
"Show my project dashboard" writes one page with chapters, datasets, publications, feedback and what is late. It counts only what is recorded; other parts say "Not recorded".

### Working with a supervisor
`project init` creates a private record on your computer. Notes are private by default. The student and supervisor roles stop mistakes but are not a login: anyone who can open the folder can read everything. To send your supervisor a copy without private notes, use `project share`; to encrypt the whole record, use `secure lock`. Type the passphrase in your own terminal, not in the chat.

## Challenge your work before you submit it

Ask: "Challenge my thesis in Defence Mode." Four reviewers read it separately, for methodology, evidence, statistics and conclusions.

1. Each challenge quotes your text or names what is missing. The program refuses a challenge that your text does not bear out.
2. You answer in your own words: defend, revise, or accept the limit.
3. The reviewer judges the answer. A promised change counts only when a new version has been read.
4. You get a report of what is open and what is settled.

This is an AI challenge. It is not peer review or your supervisor's approval, and it can miss serious problems.

## Commands

Claude runs these for you. To run them yourself, clone the repository and install `requirements.txt`:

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
