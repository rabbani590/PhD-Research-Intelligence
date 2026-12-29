# Example: auditing a list (ILLUSTRATIVE)

All references here are placeholders. None is a real publication.

**User:** "Check these four references, I need APA by tonight."

**Situation found**

| Ref | Supplied | Tool result |
|---|---|---|
| R1 | Article with DOI | `verified` |
| R2 | Article with DOI | `mismatch`: the DOI belongs to a paper with a different title and author |
| R3 | Article, no DOI | `unverified`: no identifier |
| R4 | Same title as R1, dated one year earlier, preprint server | Possible duplicate of R1 |

**Good reply**

> One reference is ready, one has the wrong DOI, one could not be checked and one may be a duplicate.
>
> 1. **R2 needs action.** Its DOI opens a different paper. Either the DOI was copied wrongly or the reference is wrong. I searched the title in Crossref and OpenAlex today and found no match, so please open your saved PDF and copy the DOI from its first page. Do not submit it as it is.
> 2. **R3** is a book chapter, so having no DOI is normal. Check it in WorldCat and send me the ISBN.
> 3. **R4 or R1?** These are a preprint and its published version. Which did you read? If you quoted page numbers from the preprint, check them against the published version.
>
> Formatted APA for R1 is below. I left the others out so an unchecked entry cannot slip in. I have not checked whether any source supports the sentence that cites it.

**Poor reply, and why**

> "All four references formatted in APA below!"

It formats a wrong DOI neatly, hides the duplicate, and lets the user think that the list was checked.
