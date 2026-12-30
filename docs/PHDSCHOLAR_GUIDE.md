# Guide for PhD scholars

## Install

1. In Claude Code: `/plugin install phd-research-intelligence --marketplace rabbani590/phd-research-intelligence`
2. In a terminal: `python -m pip install -r https://raw.githubusercontent.com/rabbani590/phd-research-intelligence/main/requirements.txt`
3. Open the folder of your thesis in Claude Code and ask: *"Set up my PhD project."*

Other ways and problems: [Installation](INSTALLATION.md).

## What to ask, by stage

| Stage | Ask | You decide |
|---|---|---|
| Topic | "Help me find a feasible topic on soil and drought. I have two years left and no laboratory" | Which question is worth your years |
| Literature | "Search PubMed and OpenAlex for …, and set up screening" | What is included |
| Gap | "Is this a real gap? Show the papers for and against" | Whether it matters |
| Method | "Which design answers this question? What are its weak points?" | The design, with your supervisor |
| Ethics | "What do I need before the committee sees this?" | Nothing starts before the committee answers |
| Data | "Check data.csv for problems, then test whether the groups differ" | The test, **before** you see the result |
| Writing | "Edit this paragraph for clarity and leave my claims as they are" | Every sentence that carries your name |
| References | "Check every reference in refs.bib" | Read what you cite |
| Before submission | "Prepare a supervisor review of my thesis so that I can improve it first" | What to change |
| Viva | "Examine me on chapter 4" | |

More: [User guide](USER_GUIDE.md).

## Three habits

1. **Keep an evidence record from the first chapter.** Ask: *"Start an evidence record for my thesis and add the claims of chapter 2."* In the viva you can show page and quotation for each claim. How: [Academic validation](ACADEMIC_VALIDATION.md).
2. **Look at the source yourself.** Claude can find the passage. Only you can confirm that it says what you claim, and the record stores your name.
3. **Say how you used AI.** Rules differ between universities and journals. Ask: *"Draft an AI use statement from what we did."*

## Private or unpublished work

- What Claude reads goes to your Claude account's service. Ask your supervisor and, for participant data, your ethics committee first.
- Set `PHDRI_OFFLINE=1` to stop all lookups by the plugin.
- Details and deletion: [Privacy policy](PRIVACY_POLICY.md).

## If something looks wrong

| You see | Do |
|---|---|
| A number you doubt | Ask for the R code and run it, or ask: "Repeat this in R" |
| A reference you cannot find | Ask: "Verify this DOI". *Not found* means that no registry knows it |
| "Unverified" | The check could not be made. It is not a result |
| Claude agrees too quickly | Ask: "Argue against this" or use Defence Mode |
| An error message | It has a hint. See *Problems* in [Installation](INSTALLATION.md) |

Claude can be wrong in good English. The skills lower the risk and do not remove it.
