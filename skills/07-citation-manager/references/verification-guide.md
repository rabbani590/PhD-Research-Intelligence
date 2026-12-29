# Verification guide

## What a DOI check proves

| Check | Proves | Does not prove |
|---|---|---|
| Correct pattern (`10.` + registrant + `/` + suffix) | It could be a DOI | That it exists |
| DOI resolves | Something is registered there | That it is this work |
| Title, year and first author agree | The reference describes that work | That the volume and pages are right |
| Crossref has no retraction notice | None was deposited | That the work was not retracted |

Not every DOI is in Crossref. Datasets, theses, software and many preprints are registered with DataCite or other agencies. A DOI absent from Crossref must be tried at `https://doi.org/` before it is called `not_found`.

## Year differences that are normal

Online-first and print dates often differ by one year. Prefer the date of the version cited (usually the issue date when it has a volume and pages), and apply one rule throughout. A gap of two or more years needs an explanation, such as a reprint, a new edition or a wrong DOI.

## Signs of a fabricated or corrupted reference

One sign is a reason to check. None is proof.

- The DOI resolves to an unrelated paper, or the journal and DOI prefix belong to different publishers.
- A real author with a plausible title that no index lists.
- Volume, issue and year that cannot go together (check against the journal's issue list).
- Page ranges that overlap another article in that issue.
- A title that restates the user's own claim very closely.
- Several references with the same pattern of missing issue numbers.

If a title search in two indexes and the journal's own table of contents finds nothing, report: "I could not find evidence that this work exists. Searched: … on …"

## Manual checks by type

| Type | Where to check | Record |
|---|---|---|
| Journal article | doi.org, then the journal's table of contents | DOI |
| Book or chapter | WorldCat, a national library, or the publisher | ISBN, edition |
| Thesis | University repository, ProQuest, EThOS, Shodhganga or similar | Repository link |
| Conference paper | Publisher's proceedings; confirm it was published, not only presented | DOI or ISBN |
| Preprint | arXiv, bioRxiv, SSRN and so on; look for a published version | Identifier **and version** |
| Dataset or software | Repository record | DOI, version, access date |
| Standard | Issuing body's catalogue; is it current or withdrawn? | Number and year |
| Law and cases | Official gazette or court database | Neutral citation |
| Archive item | Repository catalogue | Fonds, series, box, folder, item |
| Web page | Live page plus an archived copy | Access date, archive link |
| Report or grey literature | Issuing organisation's site | Report number |
| Interview or personal communication | Researcher's own records | Consent; usually cited in the text only |

## Retractions, corrections and concerns

1. Look for notices on the publisher's article page and in the Retraction Watch database (searchable through Crossref).
2. A retracted study may be cited only as retracted: say so in the text and in the reference.
3. A correction may change the figure being quoted. Read the corrected version.
4. An expression of concern is unresolved. Tell the researcher and let them decide.

## AI-suggested references

Language models produce convincing references that do not exist. Verify every item individually. A list in which nine of ten are genuine still contains one that could be treated as misconduct.
