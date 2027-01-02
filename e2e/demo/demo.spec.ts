import type { Page } from "@playwright/test";

import { addCustomer, call, day, expect, fillMarks, mailLink, must, mfaCode, openLetter, PASSWORD, publish, readyPayments, signIn, site, test, writeNotice } from "../tests/support";

// Creates one demonstration customer. Every name is invented. Never add real students.
const FIRST = "Aarav Ananya Bhavya Charan Deepa Divya Farhan Gauri Harini Imran Jaya Karthik Kavya Lakshmi Manoj Meera Nikhil Nila Omkar Pooja Rahul Riya Sanjay Tara".split(" ");
const LAST = "Bose Das Iyer Khan Kumar Nair Patel Rao Reddy Sharma".split(" ");

async function join(page: Page, slug: string, person: { email: string }) {
  const link = await mailLink(person.email, "invitation");
  const own = await (await page.context().browser()!.newContext()).newPage();
  await own.goto(site(slug));
  const answer = await call(own, "POST", "/auth/invitations/accept", { token: link.split("token=")[1], new_password: PASSWORD });
  expect(answer.status).toBeLessThan(300);
  return own;
}

test("create a demonstration school", async ({ platform, page }) => {
  test.setTimeout(600_000);
  // A second demonstration needs another address: DEMO=demo2 npm run demo
  const slug = process.env.DEMO ?? "demo";
  const customer = await addCustomer(platform, slug, "Sunrise Trust (demo)", "Sunrise School");
  await signIn(page, slug, customer.admin);
  const [school] = await must(page, "GET", "/schools");
  const url = `/schools/${school.id}`;
  const campus_id = school.campuses[0].id;
  const year = await must(page, "POST", `${url}/academic-years`, {
    name: "This year", starts_on: day(-200), ends_on: day(100),
    terms: [{ name: "Term 1", starts_on: day(-200), ends_on: day(-60) }, { name: "Term 2", starts_on: day(-50), ends_on: day(100) }],
  });
  await must(page, "POST", `/academic-years/${year.id}/make-current`, { version: 1, closes_year_id: null });
  await must(page, "POST", `${url}/boards`, { name: "CBSE" });
  const classes = await must(page, "POST", `${url}/classes`, { names: ["Class 6", "Class 7", "Class 8"] });
  const subjects = await must(page, "POST", `${url}/subjects`, {
    subjects: ["English", "Mathematics", "Science", "Tamil", "Music", "Art"].map((name) => ({ name })),
  });
  const sections = [];
  for (const item of classes) {
    await must(page, "PUT", `/academic-years/${year.id}/classes/${item.id}/subjects`, {
      version: 0,
      subjects: subjects.map((s: { id: string }, i: number) => ({ subject_id: s.id, requirement: i < 4 ? "compulsory" : "optional" })),
    });
    sections.push(...(await must(page, "POST", `/academic-years/${year.id}/sections`, {
      class_id: item.id, campus_id, sections: [{ name: "A", capacity: 30 }, { name: "B", capacity: 30 }],
    })));
  }
  await must(page, "PATCH", `${url}/student-settings`, { version: 0, number_prefix: "DS/{year}/", number_digits: 4, pen: true });
  for (const name of ["Blue", "Green"]) await must(page, "POST", `${url}/houses`, { name });
  await must(page, "POST", `${url}/consent-purposes`, { name: "Photographs", description: "School website and magazine" });
  const children: string[] = [];
  for (let i = 0; i < 48; i++) {
    const last = LAST[(i * 7) % LAST.length];
    const age = 11 + Math.floor(i / 16);
    const child = await must(page, "POST", `${url}/students`, {
      full_name: `${FIRST[(i * 5) % FIRST.length]} ${last}`,
      born_on: `${new Date().getFullYear() - age}-${String((i % 12) + 1).padStart(2, "0")}-${String((i % 27) + 1).padStart(2, "0")}`,
      gender: i % 2 ? "male" : "female",
      joined_on: day(-200), campus_id, section_id: sections[Math.floor(i / 8)].id, confirm_duplicate: true,
      mother_tongue: ["Tamil", "Hindi", "Telugu"][i % 3], address: `${i + 1} Example Street`,
      guardians: [{ relationship: i % 3 ? "mother" : "father", guardian: { full_name: `Parent ${last}`, phone: `90000${String(10000 + i)}` } }],
    });
    children.push(child.id);
  }
  for (const section of sections) {
    await must(page, "POST", `/sections/${section.id}/roll-numbers`, { order: "name" });
    await must(page, "POST", `/sections/${section.id}/houses`, {});
  }
  await must(page, "POST", `/academic-years/${year.id}/copy`, {
    name: "Next year", starts_on: day(101), ends_on: day(400), include: ["class_subjects", "sections", "teachers"],
  });
  const roles: { id: string; name: string }[] = await must(page, "GET", "/roles");
  const add = async (username: string, full_name: string, role: string, scope: object) => {
    const email = `${username}@${slug}.example.com`;
    const role_id = roles.find((r) => r.name === role)?.id;
    const { user } = await must(page, "POST", "/users", { full_name, username, email, assignments: [{ role_id, ...scope }] });
    return { id: user.id as string, page: await join(page, slug, { email }) };
  };
  await add("demo.admin", "Nandini Rao", "Organization administrator", { scope_type: "organization" });
  const teacher = await add("demo.teacher", "Suresh Iyer", "Teacher", { scope_type: "school", school_id: school.id });
  await must(page, "POST", `/sections/${sections[4].id}/teachers`, { user_id: teacher.id, starts_on: day(-30) });
  // Two weeks of attendance, up to yesterday. Today is left for the demonstration.
  await must(page, "PUT", `/academic-years/${year.id}/weekly-days-off`, { version: 0, weekly_off: [{ weekday: 7, weeks: [] }] });
  await must(page, "PATCH", `${url}/attendance-settings`, { version: 0, edit_days: 7, low_percentage: 75 });
  for (let back = 14; back > 0; back--) {
    for (const [n, section] of sections.entries()) {
      const path = `/sections/${section.id}/attendance/${day(-back)}`;
      const register = await must(page, "GET", path);
      if (register.day !== "school_day") continue;
      const marks = register.students.map((s: { student_id: string }, i: number) => ({
        student_id: s.student_id,
        status: (i === 2 && back % 3 === 0) || (i + n + back) % 17 === 0 ? "absent" : (i * back) % 13 === 5 ? "late" : "present",
      }));
      await must(page, "PUT", path, { version: 0, marks, reason: "Invented for the demonstration" });
    }
  }
  // Fees: tuition for everyone, transport for some, and payments at the desk of the accountant.
  const desk = await add("demo.accountant", "Lalitha Menon", "Accountant", { scope_type: "school", school_id: school.id });
  const { secret } = await must(desk.page, "POST", "/me/mfa/enrol");
  await must(desk.page, "POST", "/me/mfa/confirm", { code: mfaCode(secret) });
  const rules = await must(page, "PATCH", `${url}/fee-settings`, { version: 0, receipt_prefix: "SS/", cheque_return_charge: 50_000 });
  for (const name of ["Scholarship", "Brother and sister"]) await must(page, "POST", `${url}/concession-kinds`, { name });
  const head = (name: string, applies_to: string) => must(page, "POST", `${url}/fee-heads`, { name, applies_to });
  const tuition = await head("Tuition", "everyone");
  const transport = await head("Transport", "optional");
  const plan = `/academic-years/${year.id}/fee-plan`;
  let { version, instalments } = await must(page, "PUT", `${plan}/instalments`, {
    version: 0, instalments: [["Term 1", -150], ["Term 2", -20], ["Term 3", 60]].map(([name, due]) => ({ name, due_on: day(Number(due)) })),
  });
  for (const [i, item] of classes.entries()) {
    const amounts = instalments.flatMap((part: { id: string }) => [
      { fee_head_id: tuition.id, instalment_id: part.id, amount: 1_200_000 + i * 100_000 },
      { fee_head_id: transport.id, instalment_id: part.id, amount: 300_000 },
    ]);
    ({ version } = await must(page, "PUT", `${plan}/classes/${item.id}`, { version, amounts }));
  }
  for (const [i, id] of children.entries()) {
    if (i % 4 === 0) await must(page, "PUT", `/students/${id}/optional-fees`, { year_id: year.id, fee_head_ids: [transport.id] });
  }
  for (const item of classes) await must(page, "POST", `/campuses/${campus_id}/fee-charges`, { year_id: year.id, class_id: item.id });
  for (const [i, id] of children.entries()) {
    const { overdue, balance } = await must(desk.page, "GET", `/students/${id}/fees`);
    const amount = i % 5 === 0 ? 0 : i % 7 === 0 ? 500_000 : overdue;
    if (!amount) continue;
    const method = i % 3 ? "cash" : "upi";
    await must(desk.page, "POST", "/fee-payments", {
      method, reference: method === "upi" ? `DEMO${1000 + i}` : null, received_on: day(0),
      payments: [{ student_id: id, amount, balance_seen: balance }],
    }, { "Idempotency-Key": crypto.randomUUID() });
  }
  await must(page, "PATCH", `${url}/fee-settings`, {
    version: rules.version, late_rule: { days_of_grace: 10, per: "once", amount: 10_000, maximum: null },
  });
  const [kind] = await must(page, "GET", `${url}/concession-kinds`);
  const { dues } = await must(desk.page, "GET", `/students/${children[5]}/fees`);
  await must(desk.page, "POST", `/students/${children[5]}/fee-requests`, {
    kind: "concession", concession_kind_id: kind.id, percent: 50, later_charges: false,
    charge_ids: dues.map((d: { charge_id: string }) => d.charge_id), reason: "Won the district competition",
  }, { "Idempotency-Key": crypto.randomUUID() });
  // Exams: one is published, one waits for the principal in Class 8 A, and the teacher can enter marks for a third.
  const principal = await add("demo.principal", "Revathi Nair", "Principal", { scope_type: "school", school_id: school.id });
  const { secret: principalKey } = await must(principal.page, "POST", "/me/mfa/enrol");
  await must(principal.page, "POST", "/me/mfa/confirm", { code: mfaCode(principalKey) });
  const grades = (name: string, kind: string, bands: [string, number][]) =>
    must(page, "POST", `${url}/grading-scales`, { name, kind, bands: bands.map(([grade, from_percent]) => ({ grade, from_percent, description: null })) });
  const scale = await grades("Example grades", "scholastic", [["A1", 91], ["A2", 81], ["B1", 71], ["B2", 61], ["C1", 51], ["C2", 41], ["D", 33], ["E", 0]]);
  const areaScale = await grades("Example grades for areas", "co_scholastic", [["A", 0], ["B", 0], ["C", 0]]);
  const areas: { id: string }[] = [];
  for (const name of ["Discipline", "Art education"]) areas.push(await must(page, "POST", `${url}/co-scholastic-areas`, { name }));
  const exams = [];
  for (const [name, from, to, term] of [["Unit test 1", -150, -147, 0], ["Half-yearly", -80, -70, 0], ["Unit test 2", -20, -17, 1], ["Annual", 60, 70, 1]] as const) {
    exams.push(await must(page, "POST", `/academic-years/${year.id}/exams`, { name, starts_on: day(from), ends_on: day(to), term_id: year.terms[term].id }));
  }
  const inYear: { class_id: string; subjects: { id: string; name: string; requirement: string }[] }[] = await must(page, "GET", `/academic-years/${year.id}/classes`);
  for (const [c, item] of inYear.entries()) {
    const taught = item.subjects.filter((s) => s.requirement === "compulsory");
    await must(page, "PUT", `/academic-years/${year.id}/assessment-plans/${item.class_id}`, {
      version: 0, scale_id: scale.id, area_scale_id: areaScale.id, area_ids: areas.map((a) => a.id), pass_percent: 33, decimals: 0,
      subjects: item.subjects.map((s) => ({ class_subject_id: s.id, counted: s.requirement === "compulsory" })),
      exams: exams.map((exam, i) => ({
        exam_id: exam.id, weight: [10, 30, 10, 50][i],
        subjects: taught.map((s) => ({
          class_subject_id: s.id,
          parts: i % 2 === 0 ? [{ name: "Theory", maximum: 2_500, pass_mark: null }]
            : s.name === "Science" ? [{ name: "Theory", maximum: 8_000, pass_mark: 2_600 }, { name: "Practical", maximum: 2_000, pass_mark: null }]
              : [{ name: "Theory", maximum: 10_000, pass_mark: null }],
        })),
      })),
    });
    const marks = (section: number, exam: number) => Array.from({ length: 8 }, (_, i) =>
      taught.map((_, n) => (i === 6 && n === exam ? null : i === 3 && n === 1 ? 28 : 44 + ((i * 17 + n * 11 + section * 5 + exam * 7) % 52))));
    for (const n of [c * 2, c * 2 + 1]) {
      const section = sections[n].id;
      for (const e of [0, 1]) {
        await fillMarks(page, section, exams[e].id, taught, marks(n, e));
        const { students } = await must(page, "GET", `/sections/${section}/assessments?kind=exam&period_id=${exams[e].id}`);
        await must(page, "PUT", `/sections/${section}/assessments`, {
          kind: "exam", period_id: exams[e].id,
          students: students.map((s: { student_id: string }, i: number) => ({
            student_id: s.student_id, version: 0, grades: areas.map((a, k) => ({ area_id: a.id, grade: "AAB"[(i + k) % 3] })),
            remark: ["Works with care.", "Takes part well in class.", "Should practise reading every day."][i % 3],
          })),
        });
        if (e === 0 || n !== 4) await publish(page, section, exams[e].id);
      }
      if (c === 2) {
        const maths = taught.find((s) => s.name === "Mathematics")?.id;
        await must(page, "POST", `/sections/${section}/teachers`, { user_id: teacher.id, starts_on: day(-30), class_subject_id: maths });
        await fillMarks(page, section, exams[2].id, taught.filter((s) => s.id !== maths), marks(n, 2));
      }
    }
    await must(page, "PUT", `/exams/${exams[3].id}/timetable/${item.class_id}`, {
      version: 0, papers: taught.map((s, i) => ({ class_subject_id: s.id, on: day(60 + i * 2), starts_at: "09:30", ends_at: "12:30", room: null, title: null })),
    });
  }
  // Staff and salaries. The principal has no record, so that they can approve the month.
  const hr = `/hr/schools/${school.id}`;
  await must(page, "PATCH", `${hr}/settings`, { version: 0, enabled: true, day_basis: "thirty" });
  const person = (born_on: string, designation: string, more: object) => must(page, "POST", `${hr}/staff`, {
    campus_id, born_on, gender: "not_stated", phone: "9000000000", teaching: false, designation,
    employment_type: "permanent", joined_on: "2022-06-01", ...more,
  });
  const onPayroll: [{ id: string }, number][] = [
    [await person("1988-02-11", "Teacher", { user_id: teacher.id, teaching: true }), 32_000],
    [await person("1982-09-30", "Accountant", { user_id: desk.id }), 28_000],
    [await person("1979-05-04", "Driver", { full_name: "Ramu Kumar" }), 18_000],
    [await person("1991-12-19", "Office helper", { full_name: "Selvi Anand" }), 14_000],
  ];
  await must(page, "PUT", `${hr}/leave-types`, {
    version: 0, name: "Casual leave", days_per_year: 12, carry_over: 0, half_days: true, paid: true, active: true,
  });
  const [casual] = (await must(page, "GET", `${hr}/leave-types`)).items;
  await must(teacher.page, "POST", "/me/staff/leave", {
    type_id: casual.id, first_day: day(5), last_day: day(6), half: false, reason: "A family function",
  });
  await must(page, "PUT", `${hr}/salary-parts`, { version: 0, name: "Basic pay", kind: "earning", wage: true, active: true });
  const [basic] = (await must(page, "GET", `${hr}/salary-parts`)).items;
  const salaryFrom = `${new Date().getFullYear() - 1}-01-01`;
  // Invented figures for showing the screens, not the legal rates.
  for (const [kind, values] of [
    ["fund", { employee_rate: 1200, employer_rate: 1200, limit: 1_500_000 }],
    ["insurance", { employee_rate: 75, employer_rate: 325, limit: 2_100_000 }],
    ["professional_tax", { slabs: [{ from_amount: 2_000_000, amount: 20_000 }] }],
  ] as const) await must(page, "POST", `${hr}/rates`, { kind, from_day: salaryFrom, values });
  for (const [staff, rupees] of onPayroll) {
    await must(page, "POST", `/hr/staff/${staff.id}/salaries`, { from_day: salaryFrom, lines: [{ part_id: basic.id, amount: rupees * 100 }] });
  }
  const ended = new Date();
  ended.setDate(0);
  const lastMonth = ended.toLocaleDateString("sv-SE").slice(0, 7);
  await must(page, "POST", `${hr}/months/${lastMonth}`, { confirm_missing: true });
  await must(desk.page, "POST", `${hr}/payroll`, { month: lastMonth });
  // A parent with access: one result, dues to pay online with the invented provider, and a request for leave.
  await writeNotice(page, school.id);
  await readyPayments(page, school.id, slug);
  const child = children[40]; // in Class 8 B, with an open instalment
  const family = await openLetter(page, slug, school.id, child!);
  const { username } = await must(family, "GET", "/me");
  await must(family, "POST", `/family/children/${child}/leave-requests`, { first_day: day(3), last_day: day(4), kind: "family", note: "A wedding in the family" }, { "Idempotency-Key": crypto.randomUUID() });
  // Communication: news from a teacher and from the school, and a conversation with the teacher.
  const comm = `/comm/schools/${school.id}`;
  await must(page, "PATCH", `${comm}/settings`, { version: 0, enabled: true });
  const notice = (audience: object, title: string, body: string, answer_wanted = false) =>
    ({ kind: "circular", audience, texts: [{ language: "en", title, body }], answer_wanted });
  const own = await must(teacher.page, "POST", `${comm}/circulars`,
    notice({ to: "sections", ids: [sections[5].id] }, "Bring a geometry box", "We start constructions on Monday."));
  await must(teacher.page, "POST", `/comm/circulars/${own.id}/send`, { version: own.version });
  const all = await must(page, "POST", `${comm}/circulars`,
    notice({ to: "school" }, "Annual day", "Annual day is on Friday evening. Will you come?", true));
  const asked = await must(page, "POST", `/comm/circulars/${all.id}/send`, { version: all.version });
  await must(principal.page, "POST", `/comm/circulars/${all.id}/approve`, { version: asked.version });
  const { thread } = await must(family, "POST", `/family/children/${child}/threads`,
    { teacher_id: teacher.id, body: "Could we talk about the practice sheets?" });
  await must(teacher.page, "POST", `/me/threads/${thread.id}/messages`, { body: "Yes. Come on Friday after school." });
  // Transport: one route with two stops, the child on it, and this morning's trip marked.
  const bus = `/transport/schools/${school.id}`;
  const busFee = await must(page, "POST", `/schools/${school.id}/fee-heads`, { name: "School bus", applies_to: "optional" });
  await must(page, "PUT", `${bus}/settings`, { version: 0, enabled: true, fee_head_id: busFee.id, one_way_percent: 60, warning_days: 30 });
  const detail = await must(page, "GET", `/students/${child}`);
  const campus = detail.admissions[0].campus_id;
  const vehicle = await must(page, "POST", `${bus}/vehicles`, { campus_id: campus, registration: "TN 01 AB 1234", seats: 40, hired: false, contractor: null, off_road: false, checks: ["gps", "camera", "speed_governor", "attendant"] });
  const driver = await must(page, "POST", `${bus}/crew`, { campus_id: campus, kind: "driver", staff_id: null, full_name: "Murugan S", user_id: null, licence_number: null, status: "active" });
  await must(page, "POST", `${bus}/papers`, { vehicle_id: vehicle.id, kind: "Insurance", ends_on: day(12) });
  const route = await must(page, "POST", `${bus}/routes`, { campus_id: campus, name: "Anna Nagar route", vehicle_id: vehicle.id, driver_id: driver.id, attendant_id: null, status: "active" });
  const { stops } = await must(page, "PUT", `/transport/routes/${route.id}/stops`, { version: route.version, stops: [{ name: "Anna Nagar", morning_at: "07:30", afternoon_at: "16:20" }, { name: "Lake Road", morning_at: "07:45", afternoon_at: "16:05" }] });
  await must(page, "PUT", `${bus}/amounts/${year.id}`, { items: stops.map((s: { id: string }, i: number) => ({ stop_id: s.id, amount: (500 + i * 200) * 100 })) });
  {
    await must(page, "POST", `${bus}/allocations`, { student_id: child, route_id: route.id, board_stop_id: stops[0].id, leave_stop_id: stops[1].id, starts_on: day(-1) });
    const trip = await must(page, "POST", "/transport/trips", { route_id: route.id, on: day(0), direction: "morning" });
    await must(page, "PUT", `/transport/trips/${trip.id}/marks`, { student_id: child, mark: "boarded" });
  }
  // Library: a few books, one lent to the child and one to a classmate, and one e-book link.
  const lib = `/library/schools/${school.id}`;
  const libraryFee = await must(page, "POST", `/schools/${school.id}/fee-heads`, { name: "Library fines", applies_to: "optional" });
  const rule = (books: number, days: number) => ({ books, days, renewals: 1, fine_per_day: 200 });
  await must(page, "PUT", `${lib}/settings`, { version: 0, enabled: true, fee_head_id: libraryFee.id, students: rule(2, 14), staff: rule(5, 30), skip_holidays: true, hold_days: 3 });
  const shelf: [string, string, string, string[]][] = [
    ["Malgudi Days", "R. K. Narayan", "Fiction", ["L1", "L2"]],
    ["Wings of Fire", "A. P. J. Abdul Kalam", "Biography", ["L3"]],
    ["Panchatantra Stories", "Vishnu Sharma", "Stories", ["L4", "L5"]],
  ];
  for (const [name, authors, subject, numbers] of shelf) {
    const title = await must(page, "POST", `${lib}/titles`, { name, authors, subject, language: "English", version: 0 });
    await must(page, "POST", `/library/titles/${title.id}/copies`, { campus_id: campus, numbers });
  }
  await must(page, "POST", `/library/campuses/${campus}/loans`, { number: "L1", student_id: child });
  await must(page, "POST", `/library/campuses/${campus}/loans`, { number: "L3", student_id: children[41] });
  await must(page, "POST", `${lib}/digital`, { name: "Science reading list", subject: "Science", link: "https://example.org/science", staff: true, families: true, may_share: true });
  console.log(`\nDEMO ${site(slug)}\nADMIN demo.admin\nTEACHER demo.teacher\nACCOUNTANT demo.accountant (authenticator key ${secret})\nPRINCIPAL demo.principal (authenticator key ${principalKey})\nPARENT ${username}\nPASSWORD ${PASSWORD}\n`);
});
