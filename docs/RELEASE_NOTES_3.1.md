# Release notes: version 3.1.0

30 December 2026

Version 3.1 adds no new skill. It checks the 34 that exist, repairs what the checks found, and makes the path from a claim to its source visible.

## What is new

- **Supervisor Review Mode** in skill 12: 13 areas, ten parts, four categories, and nothing final before the supervisor decides. [Guide for supervisors](SUPERVISOR_GUIDE.md)
- **Evidence record** for all skills: claims, sources, exact passages, contrary evidence, who confirmed, and every earlier version. [How it works](ACADEMIC_VALIDATION.md)
- **Evaluation of an output** on eight dimensions, with the program, people and an AI kept apart.
- **216 academic scenarios** in eight fields, and a runner that measures what Claude really does, for those who have a sign-in. [Testing](TESTING.md)
- **Reference checks** report corrections and expressions of concern, and compare the journal.
- **Pilot kit** for scholars, supervisors, research assistants and reviewers.
- **Three server tools**, 40 in total.

## What was repaired

Comparing with R on random datasets found faults that the earlier tests had missed. **If you used version 3.0 for one of these, run it again:**

| Method | Problem in 3.0 |
|---|---|
| Mixed models | Many ordinary datasets were refused. In 6 of 60 trial datasets the values were wrong |
| Bayesian t-test with a very large effect (standardised difference above about 3) | The credible interval was too narrow. The Bayes factor was right |
| Spearman correlation with fewer than 10 cases | p from an approximation. Now exact |
| Mann-Whitney and Wilcoxon | p in small samples or with ties now as in R; before, slightly different |
| Regression, logistic and Cox with very large or small units | Refused without reason |
| Sample size for a correlation | 1 case too many, up to 1% for very small effects |

Security: limits now count for every file type, and keys are kept from other programs. [Audit](SECURITY_AUDIT.md)

## Update

```
/plugin marketplace update phd-research
claude plugin update phd-research-intelligence@phd-research
```

Commands, server tools and project files of version 3.0 keep working. `docs/PRIVACY.md` is now [PRIVACY_POLICY.md](PRIVACY_POLICY.md).

What was tested and what is open: [acceptance report](ACCEPTANCE_REPORT.md).
