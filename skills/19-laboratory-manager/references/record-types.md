# Record types and fields

Use with `phd.py lab record DIR --by NAME --type TYPE --data JSON`. Dates are `YYYY-MM-DD`; booking times are `YYYY-MM-DDTHH:MM` in local time. `files` is a list of paths; each file is hashed and stays where it is.

| Type | Required | Optional |
|---|---|---|
| `entry` | `title`, `text` | `experiment`, `files` |
| `correction` | `corrects` (entry id), `text`, `reason` | `files` |
| `protocol` | `title`, `files` | `protocol` and `change` (for a new version), `hazards`, `approval_required` |
| `approval` | `protocol`, `version`, `approver`, `date`, `reference` | `expires`, `files` |
| `equipment` | `name` | `model`, `serial`, `location`, `calibration_interval_days` |
| `calibration` | `equipment`, `date`, `result` (`pass` or `fail`), `reference` | `due`, `done_by`, `note`, `files` |
| `sample` | `name`, `location` | `material`, `quantity`, `parent`, `holder`, `collected`, `hazards` |
| `sample_event` | `sample`, `action` (`moved`, `transferred`, `used`, `disposed`) | `location`, `holder`, `experiment`, `note` |
| `experiment` | `title`, `protocol` | `version`, `purpose`, `samples`, `equipment` |
| `experiment_event` | `experiment`, `status` (`started`, `completed`, `abandoned`) | `note`, `override_reason`, `files` |
| `booking` | `equipment`, `start`, `end` | `experiment`, `note` |
| `cancel_booking` | `booking` | `note` |
| `deviation` | `experiment`, `what` | `found`, `impact`, `cause`, `corrective_action`, `affected_entries` |
| `deviation_update` | `deviation` | `impact`, `cause`, `corrective_action`, `close` |

Ids are given in order: N notebook, P protocol, Q equipment, S sample, E experiment, B booking, D deviation.

## Calibration states

| State | Meaning | Effect on starting an experiment |
|---|---|---|
| `in_date`, `due_soon` | Passed, and the due date has not come | None (`due_soon`: 30 days or fewer) |
| `overdue`, `failed`, `never_calibrated` | Due date passed, last result failed, or an interval is set with no record | Refused unless `override_reason` is given |
| `no_due_date` | Passed, but no interval or due date is known | None; add the interval |
| `not_tracked` | No interval and no record | Warning |

The due date is the one on the certificate if given; otherwise the last date plus the interval.

## What the hash chain shows

Each line holds the hash of the line before it. Editing, moving or removing a line breaks the chain. Two limits: lines cut from the end are found only by comparing with an earlier head hash, and a person who rewrites the whole file can compute new hashes. It is evidence against accidents and casual changes, not a signature.
