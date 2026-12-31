# Security Review: Student Records

**Date**: 2026-12-31 | **Reviewer**: Claude (AI), who also built the feature

**Result**: No known high-risk problem is open in this feature. This is a self-review. It does not replace the
independent review that the constitution requires, which matters more here because the data is about children.

The reviews of [feature 001](../../001-tenant-identity-access/reviews/security.md) and
[feature 002](../../002-academic-setup/reviews/security.md) still apply.

## What was checked

| Risk | Protection | Evidence |
|---|---|---|
| Seeing another customer's children | Forced row security on all 15 tables. References also prove the customer | `tests/isolation/`: all 56 operations tried across customers |
| Reaching another school or campus | One file decides which students a person may see | `test_school_and_campus_scope`, `test_student_visibility` |
| Too much detail for a role | Details are removed before sending. Every standard role is tested against every kind of detail | `test_every_role_and_every_kind_of_detail` |
| Teachers seeing other children | Worked out from today's assignments on each request | `test_teachers_see_only_their_own_students` |
| Guessing hidden phone numbers through search | Contacts are searched only where the person may see them | The same test |
| A former school following a child | It sees only copies made on leaving | `test_the_earlier_school_learns_nothing_new` |
| The activity history revealing details | Values and names are hidden from readers without the permission | `test_the_history_hides_what_its_reader_may_not_see` |
| Harmful files | Scanned, limited in size, pictures redrawn, documents only downloaded, formulas and XML entities refused | `test_student_documents`, `test_dangerous_files_are_refused` |
| Forgotten import files | Deleted after saving, cancelling, failing or 24 hours | `test_student_import` |
| Mass copying | Own permission, recent proof of identity, at most 10,000 students, always recorded | `test_downloads` |
| Personal data in logs or addresses | Searches are sent in the body. Logs were searched for invented names | `test_no_private_text_in_logs_or_addresses` |
| Quiet changes | Every change, viewing, import and download leaves an event | `test_every_change_viewing_and_download_leaves_an_event` |

## Open

| # | Finding | Severity | Action |
|---|---|---|---|
| 1 | An independent security review has not been done | Blocks real data | Include this feature in the review already required |
| 2 | Uploaded files and the database are not encrypted by the application | Blocks production | Use encrypted storage, already a release gate |
| 3 | PDF files are scanned but not cleaned. Someone who opens a downloaded PDF relies on their own reader | Low, accepted | Tell schools to keep PDF readers updated |
| 4 | An administrator sees how many other students share a guardian, even if those are at another school | Low, accepted | They see the number only, never who |
| 5 | Personal data in the activity history cannot be deleted yet | Known | Part of the planned deletion feature, needed before 13 May 2027 or the first real customer |
| 6 | The application's account may now run maintenance on six tables, such as rebuilding an index. It cannot read or change more than before | Low, accepted | Needed for R16 |
