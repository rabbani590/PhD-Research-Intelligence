# Threat model

What can go wrong, for whom, and what stops it. Written for version 3.1 by the assistant that wrote the code.

## What is worth protecting

| Asset | Why |
|---|---|
| Unpublished manuscripts, ideas, inventions | Lost priority, lost patent rights |
| Participant data | Harm to people, breach of consent and law |
| Truth of the research record | False references, wrong numbers, invented approval |
| Private notes between student and supervisor | Trust |
| API keys, passphrases, the computer itself | Misuse by others |

## Where trust ends

```mermaid
flowchart LR
  U[Researcher] --> C[Claude]
  C -->|tool calls| S[Server and command line, on your computer]
  F[(Your files)] --> S
  X[Files from others] -.untrusted.-> S
  S -->|terms, DOIs| W[Scholarly services]
  W -.untrusted.-> S
  S -->|results, passages| C
  C -->|text that Claude reads| A[Anthropic, under your account]
```

Dotted lines carry content that nobody has checked. It is data and never an instruction.

## Threats

| Threat | Way in | Defence | What is left |
|---|---|---|---|
| A paper tells Claude to praise it, or to send data away | Text in a PDF, web page or reply | Core rule in every skill, flags for typical wording, no tool that uploads or publishes | New wording may pass. Claude's other tools are outside this project |
| A file takes over the program | Damaged or hostile document | Type and size checks, safe parsers, tests with damaged files | Unknown faults in the parsing packages |
| A file fills memory or runs without end | Packed bombs, huge pages, endless equations | Limits on size, pixels, values and time | Large honest files can be slow |
| A file name or column name becomes a command | Names with special characters | Lists of arguments, no shell, neutral names inside formulas | None known |
| A tool reads or writes outside the project | Paths with `..` or links | `PHDRI_ALLOWED_ROOTS`; server tools never replace a file | Off by default |
| Unpublished ideas leave the computer | Search words | Only words and identifiers are sent; `PHDRI_OFFLINE=1`; patent words need your yes | Search words can reveal an idea |
| Participants are recognised | Shared datasets, quotations, maps | Risk measure, protected copy, release check, a named person decides | Rare combinations need judgement |
| Keys leak | Messages, logs, child programs, commits | Keys are taken out of messages and kept from other programs; a test searches the repository | Your own scripts receive them |
| False science looks true | Invented references, claims beyond the source, praise by a machine | Checks against registries, quotations looked up word by word, confirmation only by a named person, no label "verified" from a program | A person can confirm without reading |
| Approval or consent is invented | A request to Claude | Approval is recorded only with the committee's letter | A false letter |
| Somebody signs as the supervisor | Shared folder | Stated roles, history of changes | **Roles are not logins** |
| A changed package | Python packages | Known packages only, check for known weaknesses on GitHub | Versions are not locked |

## Not covered

Attackers with access to your user account, a manipulated Claude Code, weak passphrases, and the security of the services that are asked.
