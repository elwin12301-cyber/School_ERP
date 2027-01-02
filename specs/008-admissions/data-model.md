# Data Model: Admissions

**Date**: 2027-01-02 | **Spec**: [spec.md](spec.md) | **Decisions**: [research.md](research.md)

Conventions of features 001 to 007 apply. Every table is a customer table with forced row security. Amounts are whole
paise. **Add only** tables give the application no right to change or delete rows.

```mermaid
erDiagram
  ADMISSION_ROUND ||--o{ ROUND_CLASS : offers
  ROUND_CLASS ||--o{ APPLICATION : receives
  APPLICATION ||--o{ APPLICANT_GUARDIAN : has
  APPLICATION ||--o{ APPLICANT_DOCUMENT : has
  APPLICATION ||--o{ DECISION : gets
  APPLICATION ||--o{ APPLICANT_MONEY : pays
  ROUND_CLASS ||--o{ SELECTION_STEP : plans
  ROUND_CLASS ||--o{ DRAW : holds
  ENQUIRY |o--o| APPLICATION : becomes
```

## Module `admissions`

| Table | Fields | Rules |
|---|---|---|
| admission_settings (versioned) | school_id, enabled, enquiry_form, offer_days, keep_months, number_prefix, next_number | `keep_months` 1 to 24 |
| admission_notices (add only) | school_id, number, text, written_by, at | Needed before a round opens |
| admission_rounds (versioned) | school_id, campus_id, year_id, name, opens_on, closes_on, status (`draft`, `open`, `closed`) | Not deleted once it has applications |
| round_classes (versioned) | round_id, class_id, seats, reference_date, min_age_months, max_age_months, previous_class, documents, application_fee, application_fee_required, admission_fee, fee names, young (classes 1 to 8), young_confirmed_by, steps_on | Unique in the round. `steps_on` only when not `young` |
| applications (versioned) | round_class_id, school_id, campus_id, number, child fields of feature 003, previous school and class, social_category, notice_id, consented_at, source (`family`, `office`, `state`), entered_by, late_reason, code_hash, blocked_until, status, waiting_position, checked_at, student_id, admission_id, scrubbed_at | Number unique in the school. `admission_id` unique when set, so a former student may apply again. Child fields empty only after scrubbing |
| applicant_guardians | application_id, name, relationship, phones, email, address, occupation, is_main | At most 4 |
| applicant_documents | application_id, kind, file_key, media_type, size, added_by, checked_by, checked_at | At most 12 |
| document_requests | application_id, kind, note, asked_by, done_at | |
| check_overrides (add only) | application_id, check, reason, by, at | |
| decisions (add only) | application_id, kind (`offer`, `waiting`, `not_selected`, `accepted`, `declined`, `withdrawn`), last_day, position, reason, over_seats_reason, by, at | The newest says where it stands |
| draws (add only) | round_class_id, participants (numbers in drawn order), reason, by, at | A second one needs a reason |
| selection_steps (versioned) | round_class_id, kind (`test`, `interview`), on, starts_at, place, bring, places | Refused for `young` classes |
| step_places | step_id, application_id, marks, remark, absent, recorded_by, version | Unique together. Not above `places` |
| enquiries (versioned) | school_id, contact name, phone, child name, class_id, source, notes, responsible, next_on, status (`open`, `applied`, `closed`), reason, application_id | |
| applicant_sessions | application_id, token_hash, last_used_at | Deleted after 30 minutes without use |
| public_requests | kind, ip, school_id, at | For limits. Deleted after a day |

## Module `fees` (new tables)

| Table | Fields | Rules |
|---|---|---|
| applicant_money (add only) | school_id, campus_id, application_id, kind (`application`, `admission`), amount, method, reference, on, collector_id, from_provider, position, number, content | Number from the school's receipt series. One payment of each kind for an application, unless refunded |
| applicant_refunds (versioned) | money_id, amount, method, reason, status, asked_by, decided_by, decided_at | `decided_by` differs from `asked_by`. Not above what was paid |

## Changes to existing tables

| Table | Change |
|---|---|
| fee_entries | `carried_from` names the applicant money. Unique |
| payment_attempts | `application_id`; exactly one of it and `student_id` |
| online_payments | `application_id`, `applicant_money_id`; `entry_id` and `student_id` empty until carried over, which the database allows once |
| online_refunds | `applicant_refund_id` as an alternative to the request and entry |

## States of an application

```mermaid
stateDiagram-v2
  [*] --> received
  received --> waiting_list
  received --> offered
  received --> not_selected
  waiting_list --> offered
  waiting_list --> not_selected
  offered --> accepted
  offered --> not_selected: declined
  accepted --> admitted
  received --> withdrawn
  waiting_list --> withdrawn
  offered --> withdrawn
  accepted --> withdrawn
```

Families see `something is missing` and `being checked` instead of `received`. An offer past its last day is shown as
expired and frees the seat.

## Always true

1. An application has at most one student, and a student comes from at most one application of a stay.
2. Admitted, accepted and open offers above the seats exist only with a recorded reason.
3. A `young` class has no selection step.
4. Money of an applicant counts once in days, reports and accounts.
5. A scrubbed application holds no name, date of birth, contact or file.
