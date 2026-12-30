# Guide for the organiser

Two or three PhD scholars and one supervisor are a good start. A pilot of this size finds problems. It cannot show how good the plugin is for scholars in general.

## 1. Before

1. Ask your university whether this needs an ethics review. Feedback on a tool often does not, but the answer is the university's, and publishing the results as research usually changes it.
2. Give every person a code: scholars `PS-01`, `PS-02`, supervisors `SU-01`, research assistants `RA-01`, academic reviewers `AR-01`. Keep the list of names and codes apart from the forms. Delete it when the pilot ends.
3. Do not choose people who depend on you for a grade or a contract, or make it plain that saying no has no effect.

## 2. Send

| To | Files |
|---|---|
| Everyone | `GUIDE_FOR_PARTICIPANTS.md` and the folder `sample` |
| PhD scholar | `forms/scholar.docx` |
| Supervisor | `forms/supervisor.docx` |
| Research assistant | `forms/assistant.docx` |
| Academic reviewer | `forms/reviewer.docx` |

**Do not send this file.** It holds the answers below.

A message you can use:

> I am testing a free research plugin for Claude and would like your honest view. It takes 45 to 60 minutes with sample files, on your own computer and Claude account. Your answers are kept under a code, and you can stop at any time. Your code is ____. The guide and the form are attached. Could you send the form back by ____?

## 3. When forms come back

```
python scripts/phd.py pilot collect my-pilot PS-01.docx SU-01.docx
python scripts/phd.py pilot summary my-pilot
python scripts/phd.py pilot issue my-pilot PI-001 --status reproduced
python scripts/phd.py pilot issue my-pilot PI-001 --status fixed --note "What was changed, and in which version"
python scripts/phd.py pilot report my-pilot --out pilot-report.docx
python scripts/phd.py pilot withdraw my-pilot PS-01
```

A form without a yes in A2 is not read. Email addresses and telephone numbers are removed from the answers. Names inside sentences are not found, so read the answers before you share a report. Keep `my-pilot` out of a public repository.

## 4. Answers to the sample tasks

**references.md:** 1 and 2 are right. 3 has the DOI of another paper (the right one is 10.1162/neco.1997.9.8.1735). 4 is real and was retracted in 2010. 5 is invented.

**scores.csv:** The file was made with random numbers for this pilot. Two groups of 24. Welch's test gives t(44.9) = -2.59, p = .013, a difference of 5.3 points (95% CI 1.2 to 9.4) and g = 0.73.

**manuscript.md** has 14 planted problems: students chose their own group; words were not measured before the sessions; words are self-reported; the anxiety scale has no evidence of validity; "no previous study" without a search; the explanation of lower anxiety has no data; words per month stand for thesis progress; 408 weekly records treated as independent; sixteen outcomes with only significant ones reported; t(58.5) = 1.40 gives p = .17 and not .03; 21 of 34 is 61.8% and not 72.4%; five people left out of one group only; the third question about lasting effects is never measured; compulsory attendance does not follow from volunteers.

Five things are done properly, and a good review does not attack them: ethics approval with a reference, Welch's test, the planned sample size, the discussion of the wide interval, and the limit to one faculty.
