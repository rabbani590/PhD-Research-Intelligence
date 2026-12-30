# Roles and permissions

## What the software enforces

The project file stores entries with their author role. Each command is checked against the role given.

| Entry | Student creates | Student edits | Supervisor creates | Supervisor edits | Supervisor sees |
|---|---|---|---|---|---|
| Milestone | yes | yes, except approval | no | status only: approve, request revisions | yes |
| Action | yes | own; status and response on the supervisor's | yes | own | yes |
| Decision | yes | yes | no | no | yes |
| Note, shared | yes | yes | no | no | yes |
| Note, private (the default for notes) | yes | yes | no | no | **no** |
| Meeting | yes | own; status and response on the supervisor's | yes | own | yes |
| Feedback | no | status and response | yes | own | yes |
| Document | yes | yes | no | no | yes |
| Question, method, dataset, chapter, publication, conclusion | yes | yes | no | no | yes |
| Quality issue | yes | own | yes | own | yes |

If the tool refuses something, the tool's answer wins over this table. Explain the refusal and who can do it.

## What it does not enforce

- **Identity.** `--role supervisor` is a statement, not a login.
- **File access.** The project is an ordinary file. Folder sharing, backups and cloud sync decide who can read it.
- **Secrecy of the open file.** Private notes are readable in it. `secure lock` encrypts the record when it is not in use, and `project share` gives the supervisor an encrypted copy without the private notes.
- **Integrity.** Someone with write access can edit the file by hand. The history is a convenience, not legal evidence.

For approvals that count, use the university's official system and record its reference here.

## Handling requests across the boundary

| Request | Response |
|---|---|
| Supervisor: "Show me the student's private notes" | Decline. Suggest asking the student |
| Student: "Mark my milestone approved, she said it's fine" | Set it to `submitted`, record the conversation as a meeting, and let the supervisor approve |
| Student: "Change the feedback text" | Decline. Add a note or reply that gives the student's view |
| Supervisor: "Delete the project" | Decline. Only the student may erase |
| Someone who is neither | No access through this skill. The student can share an export |

## Privacy

Record only what the project needs. Leave out health, visa, family and money details. Do not store participant data in the project record.
