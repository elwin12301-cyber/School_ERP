# Validation: Communication

**Date**: 2027-01-02 | **Run by**: Claude (AI), who also built the feature

**Environment**: Windows 11, Docker Desktop. Invented people only.

**Result**: every automatic check passes. No school staff member or parent has tried the feature, and nothing was
sent to a real phone or mailbox.

| Check | Result |
|---|---|
| `scripts/check.ps1` | All checks passed: 949 server tests, 10 web tests, style, types, module boundaries, database match, packages and secrets |
| `npm --prefix e2e test` | 87 passed, 2 failed, 7 skipped (keyboard tests, which run only at desktop size). Both failures were tests that did not wait: for a notice still being sent, and for a list of classes still loading. After the repair, both files passed: 8 of 8 |
| Isolation tests | Cover every operation, for other customers, schools and campuses |
| `python -m tests.load.comm_timing` | 2,000 guardians, one worker, local mail server: a notice in 112 s (limit 600 s), an alert in 111 s (limit 120 s). Screens within 0.5 s |

## Scenarios of the guide

| Scenario | Browser test | Server test |
|---|---|---|
| 1. Circular | A section and the whole school, with approval and an answer | Yes |
| 2. Alert | No | Yes |
| 3. Automatic | The settings screen opens. No rule is turned on | Yes, including a corrected absence |
| 4. Conversation | Guardian, teacher and a leader with a reason | Yes |
| 5. Ways | No | Yes, with the invented provider |

## Limits found

- **The alert is close to its limit.** A real mail server is slower than the local one, so 2,000 emails in two
  minutes will need more than one worker. Measure again with the chosen mail service.
- A family's news page shows a notice after it is opened or reloaded, not while it stays open.
- In admissions (feature 008), saving "Add a class" before the class list has loaded is refused with a message.

## Success criteria not proven

- SC-001 is a time for a real person. Only automatic journeys were run.
- SC-006: see the [accessibility review](accessibility.md). Keyboard-only use was not tried.

## Only people can confirm

- Office staff: that writing and approving is quick enough.
- Parents: that the messages are understood.
- A lawyer: consent, notices to families and retention.
