# Qualitative analysis records

The `qual` commands keep transcripts, codebook, codings, themes and memos in `qualitative.json` in the project folder. Skill 16 explains the methods. This page explains how the record works.

## The chain of evidence

Theme, coding, exact words, segment, file with its hash. `qual trace` prints this chain for every theme.

- **Quotations.** A coding is stored only if its words stand in the named segment. Spacing and the shape of quotation marks and dashes may differ. Words, case and punctuation may not. The stored text is always the transcript's own, with start and end position.
- **Who coded.** Each coding has a person's name, or is marked as an AI suggestion with the name of the system. A suggestion enters counts and themes only after a named person accepts it. It keeps its mark for good and never enters agreement figures.
- **Codebook.** Every change makes a new version, keeps the old definition with a reason, and lists codings to check again.
- **Themes.** A theme needs a claim and supporting codings. The report warns about support from one speaker and about missing contrary cases.

Nothing here validates an interpretation. The output says so.

## Commands

| Command | Purpose |
|---|---|
| `pseudonymise` | Replace names from a map that you supply |
| `init`, `import`, `show`, `status` | Project and transcripts |
| `define`, `merge`, `codebook` | Codebook |
| `code`, `narrative`, `review`, `memo` | Coding, story elements, suggestions, memos |
| `relate`, `core` | Axial and selective coding |
| `theme`, `trace` | Themes and their evidence |
| `content`, `stories`, `saturation` | Counts, story sequences, new codes per transcript |
| `agreement`, `alpha` | Cohen's kappa and Krippendorff's alpha |
| `verify-quotes`, `export` | Check a chapter; export quotations |

## Transcripts

`Name: text` starts a turn. A name may be followed by a time in brackets, and a line without a name continues the turn. A label that appears once and is not written like a name is treated as ordinary text. Caption files (`.vtt`, `.srt`) are joined into sentences and turns. Check the speaker list after import.

## Checks against published values

Krippendorff's alpha for nominal data reproduces three worked examples in Krippendorff's "Computing Krippendorff's Alpha-Reliability" (2011): .095, .692 and .743. Kappa uses the same function as skill 02.

## Privacy

- The project file holds transcript text in plain form. It is excluded from git through a `.gitignore`, and is not encrypted by these commands. `secure encrypt` makes an encrypted copy.
- The name map is used once and not stored.
- Identifier flags find patterns: email addresses, numbers, titles with names, capitalised words. They are tuned to English and miss much. A person has to read the text.
- No command in this group uses the network.

## Limits

- Agreement works on whole segments, for two coders at a time in a project. `qual alpha` takes any number of coders from a table.
- Text only: no audio, video, images or automatic transcription.
- Capitals in other languages, such as German nouns, cause many false name flags.
- `verify-quotes` cannot tell a participant's quotation from one taken from the literature.

## Tests

`tests/test_qualitative.py` and 18 command scenarios in `tests/benchmarks/qualitative.yaml`.
