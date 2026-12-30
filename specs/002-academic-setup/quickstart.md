# Validation Guide: Academic Setup

**Status**: Built. The latest results are in [validation.md](reviews/validation.md).

## Prerequisites and start

Start the system as in the [README](../../README.md), then apply the new tables:

```powershell
docker compose up -d --build
docker compose exec api erp migrate
```

Use a customer onboarded in feature 001, with a second campus, a school administrator, a principal and two
teachers.

## Automated checks

```powershell
./scripts/check.ps1
npm --prefix e2e test
docker compose exec api pytest tests/isolation -s
```

Expected: all pass. The isolation report lists every operation in both features'
[API contracts](contracts/openapi.yaml).

## Scenarios

### 1. Set up a year (Story 1)

1. As the school administrator, open Academic setup and create a year with two terms.
2. Create a second year whose dates overlap the first.
3. Make the first year current.

Expected: step 2 is refused and names the overlapping year. After step 3, everyone sees the current year.

### 2. Classes, boards and sections (Story 2)

1. Add the board CBSE and pick classes from the suggested list.
2. Add the board Cambridge International and a second "Class 8" for it.
3. Add sections A, B and C to the CBSE Class 8 at the first campus.
4. As a person with a role only at the second campus, open one of those sections by its address.

Expected: step 1 never asks for a board for each class. After step 2, both classes show their board. Step 4
shows "not found".

### 3. Subjects (Story 3)

1. Add subjects, and choose compulsory and optional ones for Class 8.
2. Copy them to Class 9, checking the preview first.
3. In Class 11, create the combination "Science with Mathematics".

Expected: the preview matches the result. The combination exists only in Class 11.

### 4. Teachers (Story 4)

1. As the principal, assign a class teacher and a subject teacher to section A.
2. Sign in as the subject teacher.
3. Deactivate that teacher's account and view section A again.

Expected: the teacher sees only their own work. After step 3, the subject is listed as needing a teacher.

### 5. Next year (Story 5)

1. Copy the current year with everything included.
2. Make the new year current, then rename Class 8.
3. View the old year, and try to change it.
4. As the organization administrator, reopen it with a reason.

Expected: the counts match the preview. The old year keeps the old name and cannot be changed until step 4.
All changes appear in Activity.
