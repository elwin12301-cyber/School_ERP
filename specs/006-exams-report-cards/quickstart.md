# Validation Guide: Exams and Report Cards

**Status**: Not built yet. This is how the finished feature will be checked.

## Prerequisites and start

```powershell
docker compose up -d --build
docker compose exec api erp migrate
```

Use the demonstration school (`npm --prefix e2e run demo`). You need an administrator, a principal, a teacher with a
subject and a class teacher. **Use only invented students and marks.**

## Automated checks

```powershell
./scripts/check.ps1
npm --prefix e2e test
docker compose exec api python -m tests.load.exam_timing
```

Expected: all pass. Isolation covers every operation in the [API contract](contracts/openapi.yaml).

## Scenarios

### 1. Set up (Story 1)

Make a grading scale, a half-yearly exam (weight 40) and an annual exam (weight 60). Give science theory 80 and practical
20. Try weights of 40 and 50. Copy the plan to another class.

Expected: the wrong weights are refused. The copy names subjects that the other class does not have.

### 2. Enter marks (Story 2)

As the science teacher, enter marks for a section with one student absent and one exempt. Try 85 of 80. Turn the
connection off, enter more, and turn it on. Submit with one student missing, then complete it.

Expected: only the wrong mark is refused. Nothing is lost. The missing student is named. Other subjects cannot be opened.

### 3. Check and publish (Story 3)

As the principal, look at progress, return the sheet with a note, and let the teacher submit it again. Publish with a
sheet missing, then complete it and publish.

Expected: publishing is refused while a sheet is missing. Afterwards nobody can change marks.

### 4. Report cards (Story 4)

Print the section. Compare three cards with a calculation by hand. Change the grading scale's name and a student's name,
and print again.

Expected: the numbers agree. The printed cards stay the same.

### 5. Correct (Story 5)

As the teacher, ask to change 45 to 54. Try to approve it. Approve it as the principal.

Expected: the teacher cannot approve. The new card says "Revised" with its date, and the first one can still be opened.

### 6. Areas and remarks (Story 6)

As the class teacher, grade art and sports and write remarks. Require remarks in the settings, and leave one out.

Expected: publishing is refused until it is written.

### 7. Timetable (Story 7)

Plan five papers. Put two at the same time for one class, and one on a holiday.

Expected: the first is refused. The second is a warning.

### 8. Result sheet (Story 8)

Open the result sheet as the principal and as a subject teacher, and download it.

Expected: averages and counts agree with the cards. The teacher sees only their subject and cannot download.

## Measured by people

SC-001 and SC-002 need a trial with teachers and invented data.
