# Research Defence Mode

Four reviewers challenge a manuscript before it is submitted: **methodology**, **evidence**, **statistics** and **conclusions**. Each works apart from the others. The program checks that every challenge rests on the text, and keeps the record of answers.

It is an AI challenge. It is not peer review, not an examination, and not an independent human reviewer. Never let the author report it as one.

## 1. Prepare

Ask for the manuscript, the discipline, and a folder for the record. It holds the full text of an unpublished work, so keep it off shared drives.

```
phd.py defence start ./defence thesis.docx --title "Working title"
phd.py defence start ./defence chapter1.docx chapter2.docx chapter3.docx
```

The result gives the path of `manuscript.txt` and leads for each reviewer, for example p-values that do not follow from their test statistics.

## 2. Review

**With agents (Claude Code):** start the four agents `phd-research-intelligence:methodology-reviewer`, `evidence-reviewer`, `statistics-reviewer` and `conclusions-reviewer`, together if possible. Give each only the path of `manuscript.txt`, its own leads, the discipline and the approach. Do **not** pass on what the author said, the other reviews, or your own opinion.

**Without agents:** read `${CLAUDE_PLUGIN_ROOT}/agents/methodology-reviewer.md` and the other three, one after the other. Carry out one review completely and save it before you open the next. Set `"separate_context": false`, because you have seen the conversation. The report says so.

Save each reply unchanged as a JSON file, then:

```
phd.py defence add ./defence methodology.json
```

The program refuses a challenge if its quotation is not in the manuscript, or if something called missing is there. Give a refused challenge back to its reviewer once, with the reason. Do not reword it yourself to get it through. Do not drop or soften a saved challenge, even if you disagree.

## 3. Present

Start with `defence status`. Show critical challenges first, then major ones. Where two reviewers challenge the same words (`same_text_as`), present them together. Name pages that nobody read and areas not reviewed. Give no pass mark and no prediction.

## 4. Answer

The **author** answers. Ask one question at a time, critical ones first, and wait. Three honest answers are possible:

| `--how` | Means |
|---|---|
| `defend` | The challenge is wrong or already dealt with. Gives the reason and the page |
| `revise` | The author will change the text or the analysis |
| `accept_limit` | It is right and cannot be changed. The text says what it limits |

```
phd.py defence answer ./defence --id D1 --how revise --text "I will describe the result as an association in the abstract and on page 40." --by "Ana Diaz"
```

Write down what the author says. You may help to make it clear. Do not write a defence that the author does not hold or cannot explain, and do not help hide an error.

## 5. Judge

Give the challenge, the answer and the manuscript path back to the same kind of reviewer and ask: does this answer settle the challenge? A confident tone settles nothing. New evidence, a page that deals with it, or a changed text can.

```
phd.py defence judge ./defence --id D1 --outcome stands --reason "Page 40 still says that groups reduce burnout." --by "conclusions reviewer"
```

If you are not sure, the challenge stands. The one who answered cannot judge.

## 6. New version

```
phd.py defence revise ./defence thesis-v2.docx
```

This reads the new text and shows for each challenge whether the words changed. A `revise` answer can be resolved only after this step, and not while the challenged words are still there. Changed words are not yet a solution: the reviewer reads the new passage. After large changes, run the four reviews again on the new round.

## 7. Report

```
phd.py defence report ./defence --out defence-report.md        # or .docx
```

Suggest that the author take open critical challenges to the supervisor, and a statistical one to a statistician. If the university or journal asks about the use of AI, the author declares it.

## What it cannot do

- It sees the manuscript only: not the data, the code or the cited sources. Use skills 07, 05 and 17 for those.
- Reviewers of the same model can share a blind spot. Four that agree are not four independent people.
- It can miss serious problems. No open challenge does not mean that the work is ready.
