import type { Page } from "@playwright/test";

import { addCustomer, call, day, expect, mailLink, must, PASSWORD, signIn, site, test } from "../tests/support";

// Creates one demonstration customer. Every name is invented. Never add real students.
const FIRST = "Aarav Ananya Bhavya Charan Deepa Divya Farhan Gauri Harini Imran Jaya Karthik Kavya Lakshmi Manoj Meera Nikhil Nila Omkar Pooja Rahul Riya Sanjay Tara".split(" ");
const LAST = "Bose Das Iyer Khan Kumar Nair Patel Rao Reddy Sharma".split(" ");

async function join(page: Page, slug: string, person: { email: string }) {
  const link = await mailLink(person.email, "invitation");
  const own = await (await page.context().browser()!.newContext()).newPage();
  await own.goto(site(slug));
  const answer = await call(own, "POST", "/auth/invitations/accept", { token: link.split("token=")[1], new_password: PASSWORD });
  expect(answer.status).toBeLessThan(300);
  await own.context().close();
}

test("create a demonstration school", async ({ platform, page }) => {
  test.setTimeout(300_000);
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
  for (let i = 0; i < 48; i++) {
    const last = LAST[(i * 7) % LAST.length];
    const age = 11 + Math.floor(i / 16);
    await must(page, "POST", `${url}/students`, {
      full_name: `${FIRST[(i * 5) % FIRST.length]} ${last}`,
      born_on: `${new Date().getFullYear() - age}-${String((i % 12) + 1).padStart(2, "0")}-${String((i % 27) + 1).padStart(2, "0")}`,
      gender: i % 2 ? "male" : "female",
      joined_on: day(-200), campus_id, section_id: sections[Math.floor(i / 8)].id, confirm_duplicate: true,
      mother_tongue: ["Tamil", "Hindi", "Telugu"][i % 3], address: `${i + 1} Example Street`,
      guardians: [{ relationship: i % 3 ? "mother" : "father", guardian: { full_name: `Parent ${last}`, phone: `90000${String(10000 + i)}` } }],
    });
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
    await join(page, slug, { email });
    return user as { id: string };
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
  console.log(`\nDEMO ${site(slug)}\nADMIN demo.admin\nTEACHER demo.teacher\nPASSWORD ${PASSWORD}\n`);
});
