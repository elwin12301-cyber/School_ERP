# Validation Guide: Student Attendance

**Status**: Built. The latest results are in [validation.md](reviews/validation.md).

## Prerequisites and start

```powershell
docker compose up -d --build
docker compose exec api erp migrate
```

Use the demonstration school (`npm --prefix e2e run demo`), which has sections, students and a class teacher.
Add a second section without a class teacher. **Use only invented students.**

## Automated checks

```powershell
./scripts/check.ps1
npm --prefix e2e test
docker compose exec api pytest tests/isolation -s
docker compose exec api python -m tests.load.attendance_timing
```

Expected: all pass. The isolation report lists every operation in the [API contract](contracts/openapi.yaml).

## Scenarios

### 1. Mark (Story 1)

1. On a phone, sign in as the class teacher and open today's register.
2. Mark two absent and one late, and save. Change one of them.
3. Turn the connection off, change a mark, save, turn it on, and save again.
4. As a subject teacher of the section, look for its attendance.

Expected: everyone starts as present. The marks stay on the screen in step 3 and are saved once. Step 4 finds
nothing.

### 2. School days (Story 2)

1. Set Sundays and second Saturdays as days off. Add a holiday for one campus and an extra working Saturday.
2. Add a holiday for a date that is already marked.

Expected: only school days can be marked. Step 2 names the number of registers and asks for confirmation. The
marks are still visible afterwards.

### 3. Today (Story 3)

As the school administrator, open today's attendance, and record a call to one guardian.

Expected: unmarked sections, the one without a class teacher, and absent students with contacts are shown. An
accountant finds nothing.

### 4. Corrections (Story 4)

1. The next day, change yesterday's register as the class teacher, then as the principal.
2. Close the year and try again.

Expected: the teacher is refused. The principal must give a reason, and both values stay visible. The closed year
refuses everyone.

### 5. Leave (Story 5)

Record three days of leave across a holiday, including a day already marked absent. Then shorten it.

Expected: the absent day becomes leave, coming days are proposed as leave, and shortening reverses the later days.

### 6. Registers and percentages (Story 6)

Open the month of a section with a student who joined in the middle and one who moved. Calculate two percentages by
hand. Download the register.

Expected: the numbers agree with the [definition](data-model.md), and the file matches the screen.

## Measured by people

SC-001 (marking 40 students in under 1 minute) needs a trial with teachers on their own phones.
