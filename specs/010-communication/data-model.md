# Data Model: Communication

**Date**: 2027-01-02 | **Spec**: [spec.md](spec.md) | **Decisions**: [research.md](research.md)

Conventions of features 001 to 009 apply. Every table is a customer table with forced row security. **Add only** tables
give the application no right to change or delete rows.

```mermaid
erDiagram
  CIRCULAR ||--o{ CIRCULAR_TEXT : says
  CIRCULAR ||--o{ RECIPIENT : for
  RECIPIENT ||--o{ DELIVERY : by
  THREAD ||--o{ THREAD_MESSAGE : holds
```

| Table | Fields | Rules |
|---|---|---|
| comm_settings (versioned) | school_id, enabled, email_on, quiet_from, quiet_to | Off until turned on |
| comm_accounts (versioned) | school_id, way (`sms`, `whatsapp`), provider, key_id, secret, monthly_limit, tested_at, on | Secret encrypted. One for a school and way |
| comm_rules (versioned) | school_id, event (`absence`, `result`, `fee_due`, `fee_overdue`, `leave`, `admission`), on, send_at, texts | Off until turned on |
| circulars (versioned) | school_id, campus_id, kind (`circular`, `alert`, `automatic`), audience, answer_wanted, file_key, media_type, send_at, status (`draft`, `waiting`, `sending`, `sent`, `withdrawn`), written_by, approved_by, sent_at, withdrawn_by, reason, event_key | `event_key` unique when set. School and campus circulars are approved by another person before `sending`. Text and audience never change after `sending`, enforced by the database |
| circular_texts | circular_id, language, title, body | At least one. Locked with its circular |
| comm_recipients | circular_id, guardian_id, user_id or application_id, student_ids, portal, seen_at, answer, answered_at | One for a circular and person |
| comm_deliveries | recipient_id, way (`email`, `sms`, `whatsapp`), status (`waiting`, `sending`, `sent`, `delivered`, `failed`, `unknown`, `not_possible`), reason, tries, at | One for a recipient and way. The address is not copied |
| comm_preferences | guardian_id or user_id, way, allowed, agreed_at, set_by | No row: email allowed, phone ways not allowed |
| comm_threads | school_id, student_id, guardian_id, guardian_user_id, teacher_id, last_at | One for the three |
| comm_thread_messages (add only) | thread_id, by, body, at, seen_at | `seen_at` is set once by the other side |
| comm_thread_openings (add only) | thread_id, by, reason, at | |

`seen_at` of a message is the one column of an add-only table that may be set, through a column right.

## States of a circular

```mermaid
stateDiagram-v2
  [*] --> draft
  draft --> waiting: school or campus, ask approval
  waiting --> draft: changed
  waiting --> sending: another person approves
  draft --> sending: section, students or alert
  sending --> sent
  sending --> withdrawn
  sent --> withdrawn: with a reason
```
