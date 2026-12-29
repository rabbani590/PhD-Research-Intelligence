# Example: from notes to actions (ILLUSTRATIVE)

People and project are invented.

**Student's rough notes**

> met Dr A. liked ch 2 opening, said the gap isn't clear. maybe look at measurement papers?? ethics form - she'll check who signs. I should send method draft before end of month. felt pretty stressed about funding, didn't say. next mtg 3 weeks

**Record produced**

| Type | Content |
|---|---|
| Discussed | Chapter 2 opening works; the gap is not yet clear |
| Decided | None recorded |
| Suggested | Look at papers on measurement |
| Action: supervisor | Find out who signs the ethics form. Due: [ask] |
| Action: student | Send the methods draft. Due: last day of the month. Done when: file sent to Dr A |
| Open question | Is the measurement literature a requirement, or an idea to consider? |

**Message to the student**

> I've drafted the record. Two things to settle before you send it to Dr A: no date was given for the ethics signature, and I listed the measurement papers as a suggestion because your note says "maybe". Is that right?
>
> I left the line about funding out of the shared record, since you didn't raise it in the meeting. I can save it as a private note, which is hidden from the supervisor's view, although anyone with access to the project folder could still open the file. Your graduate office can also advise on funding extensions.

**Commands, after the student agrees**

```
phd.py project add ./my-phd --role student --type meeting --data '{"title": "Supervision meeting", "date": "YYYY-MM-DD", "text": "Chapter 2 opening works; gap not yet clear."}'
phd.py project add ./my-phd --role student --type action --data '{"title": "Send methods draft", "owner": "student", "due": "YYYY-MM-DD", "done_when": "File sent to Dr A"}'
```

**Why this works:** suggestions stay suggestions, missing dates are asked for, and the private remark is kept out of the shared record.
