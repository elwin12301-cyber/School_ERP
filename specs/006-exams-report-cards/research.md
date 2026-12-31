# Research: Exams and Report Cards

**Date**: 2026-12-31 | **Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

Technology choices from features 001 to 005 stand and are not repeated. No new package is needed.

## R1. Exact marks and rounding (FR-008, FR-014, SC-003)

- **Decision**: A mark is a whole number of hundredths. Percentages are calculated as exact fractions. Only the figure
  that is shown is rounded, half upwards, to the 0, 1 or 2 decimals of the plan. Grade and passing are decided from the
  shown figure.
- **Rationale**: Nobody can see "33" on a card and "not passed" beside it because the true figure was 32.996.
- **Alternatives considered**: Ordinary decimal numbers in the browser (inexact); judging the unrounded figure (exact, but
  impossible to explain to a family).

## R2. How a result is calculated (FR-014)

1. **Subject in one exam**: marks obtained divided by maximum marks, over the parts that apply. Absent counts as zero.
   Exempt parts are left out of both.
2. **Subject in a term or year**: the exam percentages, multiplied by their weights, divided by the weights of the exams
   that apply to the student.
3. **Total**: for one exam, all marks divided by all maximum marks. For a term or year, the average of the subjects. Only
   subjects that count are used.
4. **Passed subject**: the percentage reaches the plan's pass percentage, and each part that has a pass mark reaches it.
   Over several exams, parts with the same name are added up and compared with their added pass marks. In one exam, being
   absent means not passed.
5. **Passed result**: every subject that counts is passed.

- **Rationale**: It works with theory, practical and internal parts without special rules for a board.
- **Limit**: "Best of three tests", grace marks and grades by position among students are not possible yet. Boards and
  schools that use them need to say so before real use.

## R3. Weights (FR-001, FR-003)

- **Decision**: One weight for each exam, as a share of the year. The shares within a term follow in proportion. An exam
  with weight 0, such as a pre-board or re-exam, gets its own result but does not count.
- **Rationale**: Two sets of weights could contradict each other.
- **Consequence**: A term's result and the year's result use the same relation between exams.

## R4. Grading scales (FR-002, FR-003)

- **Decision**: Each grade stores only where it begins. It reaches up to the next one. The lowest begins at 0.
- **Rationale**: Gaps and overlaps are impossible, also for percentages with decimals. 90.5 is always in one grade.
- **Alternatives considered**: "From" and "to" for each grade, which leaves a gap between 90 and 91.

## R5. Which students are listed (FR-009)

- **Decision**: Students with a place in the section on the exam's last day who take the subject. A publication covers
  students with a place in the section on the last day of the exam, term or year.
- **Consequences**:
  - A student who moves to another section of the same class keeps marks, and gets the year's card in the new section.
  - A student who joined later is not listed. The exam's weight is shared among the others, and the card says so.
  - After a move to another class, earlier exams do not count. An administrator can add the student to an exam of the new
    class with a reason and enter marks.
- **Alternatives considered**: The place on today's date (lists change after the exam).

## R6. Publishing fixes a copy (FR-005, FR-016, SC-009)

- **Decision**: Publishing stores the finished content of each report card: names, marks, percentages, grades, attendance
  and remarks. The application's database account can add these rows, and cannot change or delete them.
- **Rationale**: Later changes to scales, names or attendance cannot reach an issued card. The constitution requires it.
- **Consequence**: Storage grows by one small document for each student and result. **Estimate**: 4 KB each, or about
  500 MB for a school of 5,000 students with five results a year over five years. To be measured in the build.
- **Alternatives considered**: Calculating again with old versions of all rules (every later change to the program could
  alter old results).

## R7. What was previewed is what is published (FR-015)

- **Decision**: The preview has a fingerprint of its content. Publishing calculates again with the marks locked, and
  refuses if the fingerprint differs.
- **Rationale**: The principal approves what was on the screen, even if a teacher or attendance changed something
  meanwhile.
- **Late students**: If a student was added after publishing, publishing again adds only the missing cards.

## R8. Changes to the plan (FR-005)

| Situation | What happens |
|---|---|
| No marks yet | Free to change |
| Marks entered, not published | The number of affected sheets is shown and must be confirmed. A lower maximum than an entered mark is refused |
| An exam is published | Its parts, the scale, pass percentage and decimals stay for that class and year |
| A term or year is published | The weights it used stay too |

New exams can be added until the year is published. There is no "unpublish". A wrong mark is corrected by R9.

- **Risk**: A wrong plan that is noticed only after publishing cannot be repaired in this release. The preview shows the
  whole calculation to prevent it.

## R9. Corrections (FR-020, FR-021)

- **Decision**: As with fees, a request waits until a second person approves it. Approval changes the mark, and issues a
  new revision of every published card that contains it, calculated with the rules stored at publishing. Grades of
  co-scholastic areas and remarks are corrected the same way.
- **Ranks**: Only the corrected student's rank is calculated again. Cards of others are not issued again, and staff see
  the current order in the result sheet. Ranks are off at first.

## R10. Saving marks (FR-010)

- **Decision**: The version is checked for each student, not for the sheet. Valid students are saved, and problems are
  returned by name. The screen saves while the teacher types, and keeps unsaved marks visible when the connection is lost.
- **Rationale**: Forty marks must not be lost because of one. Two people can work on one sheet safely.
- **Privacy**: Marks are not stored in the browser after the page closes. The page warns before leaving with unsaved marks.

## R11. Printing (FR-023, SC-004)

- **Decision**: As with receipts, the browser prints. One page holds every card of a section, each on its own sheet of A4,
  and the browser can save it as one PDF.
- **Rationale**: It shows every Indian script correctly without new packages or fonts on the server.
- **Consequence**: Printing goes section by section. SC-004 for a school of 1,000 means about 25 prints.
- **Alternatives considered**: PDF files made by the server. Better when the parent portal needs files for families, and
  should be decided there.

## R12. Attendance (FR-019)

- **Decision**: Feature 004 gives attended and held days from the start of the year to the last day of the period, or to
  the day of publishing if that is earlier.

## R13. Who may do what (FR-007, FR-030)

- **Decision**: As in feature 004, a teacher's permission reaches only their assignments of today. Wider permissions are
  separate.
- **Same person**: Someone may publish marks that they entered themselves, because small schools need it. The preview says
  so, and the history keeps it. Corrections always need two people.

## R14. Board rules (FR-006)

- **Finding**: No current official document for marks, pass marks or grades of CBSE or CISCE was confirmed in this check
  (see the spec's legal notes).
- **Decision**: No built-in board plans or scales. The demonstration school gets invented ones, called examples.
