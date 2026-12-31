# Validation Guide: Student Records

**Status**: Built. The latest results are in [validation.md](reviews/validation.md).

## Prerequisites and start

Start the system as in the [README](../../README.md), then apply the new tables:

```powershell
docker compose up -d --build
docker compose exec api erp migrate
```

Use a customer with two schools, one of them with two campuses. Prepare a current and a planned year with
classes and sections ([feature 002 guide](../002-academic-setup/quickstart.md)). You need an organization
administrator, a school administrator, a principal, a class teacher, a subject teacher and an accountant.

**Use only invented students.** Real student data must not be entered.

## Automated checks

```powershell
./scripts/check.ps1
npm --prefix e2e test
docker compose exec api pytest tests/isolation -s
```

Expected: all pass. The isolation report lists every operation in the
[API contract](contracts/openapi.yaml).

## Scenarios

### 1. Add students (Story 1)

1. As the school administrator, add a student with two guardians, and leave the proposed number.
2. Add a brother or sister and choose the same guardians. Change one phone number.
3. Add a student with the name and date of birth of the first.
4. Change the first student's name.

Expected: numbers follow each other. The new phone number shows for both children. Step 3 warns before saving.
Step 4 asks for a reason, and the history shows both names.

### 2. Places (Story 2)

1. Enrol several students in a section, then enrol one of them in another section.
2. Move that student from next week.
3. Give roll numbers by name, then record subject choices.

Expected: step 1 refuses the second place and offers a move. The first section shows the student until the day
before the move. Each roll number is different.

### 3. Who sees what (Story 3)

1. Open the same student as each of the six people. Compare with the
   [permission contract](contracts/permissions.md).
2. End the class teacher's assignment as of yesterday, then open the student's address again.
3. Turn on PEN only, and edit the student's restricted details.
4. Read the history as someone who has `audit.view` but no student permissions.

Expected: only permitted details appear. After step 2 the student is not found. Step 3 offers PEN alone, and
the viewing is in the history. In step 4 no names or values are visible.

### 4. Import (Story 4)

1. Download the template and fill in 1,000 invented students with ten mistakes. Upload it.
2. Correct the file, upload it again, check the proposed guardian matches and confirm.
3. Upload the same file again.

Expected: step 1 lists every mistake with its row and saves nothing. Step 2 saves everyone. Step 3 leaves out
every row. No import file remains in storage afterwards.

### 5. Next year (Story 5)

1. Promote a section with one student repeating and one not continuing. Preview first.
2. Correct one place, then make the new year current while another section is undecided.

Expected: the preview and the result agree. This year's list is unchanged. The number of undecided students
is shown and must be confirmed.

### 6. Leaving and transfer (Story 6)

1. Record leaving, then a certificate number and a copy. Use the same number for another student.
2. Readmit the student.
3. As the organization administrator, transfer a student to the other school. Change the address there, then
   open the student as the first school's administrator.

Expected: the second use of the number is refused. Readmission keeps the history and gives a new admission
number. The first school sees its own history but not the new address.

### 7. Documents and consents (Story 7)

1. Add a PDF and a picture, then the harmless EICAR test file.
2. Open a document as the principal. Look for it as the class teacher.
3. Record the privacy notice, give a consent and withdraw it.

Expected: the test file is refused. The viewing is in the history, and the class teacher sees no sign of the
documents. The consent shows as withdrawn, with both entries kept.

### 8. Houses (Story 8)

Create two houses and share out a section. Expected: the counts differ by no more than one. A school without
houses shows nothing about them.

## Measured by people

SC-001, SC-002 and SC-005 need a trial with school staff and invented data.
