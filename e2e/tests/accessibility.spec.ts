import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";

import { addStaff, addStudents, chargeClass, fillMarks, openLetter, publish, readyExams, readyFees, readyPayments, readyPlan, call, day, expect, mfaCode, must, readySchool, settle, signIn, site, test, writeNotice } from "./support";

async function checkScreen(page: Page, name: string) {
  await expect(page.getByText("Loading", { exact: true })).toHaveCount(0);
  await expect(page.locator("h1, [role=dialog]").first()).toBeVisible();
  for (const colorScheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
    // React Aria's hidden announcer refers to a finished button for 7 seconds, even one that is gone.
    const { violations } = await new AxeBuilder({ page })
      .exclude("[data-live-announcer]")
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    const found = violations.map((v) => `${v.id}: ${v.nodes.slice(0, 3).map((n) => `${n.html} ${n.failureSummary}`).join("; ")}`);
    expect.soft(found, `${name}, ${colorScheme}`).toEqual([]);
  }
  const wide = () =>
    page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect.soft(await wide(), `${name} scrolls sideways`).toBeLessThanOrEqual(0);

  // Other languages run right to left, or need much longer words. The page is thrown away after.
  await page.evaluate(() => {
    document.documentElement.dir = "rtl";
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const text = walker.currentNode.textContent ?? "";
      if (/\S/.test(text)) walker.currentNode.textContent = `${text} ${text}`;
    }
  });
  expect.soft(await wide(), `${name} breaks with long right-to-left text`).toBeLessThanOrEqual(0);
}

test("screens before signing in", async ({ page, customer }) => {
  for (const path of ["/", "/forgot-password", "/invitation#token=x", "/reset-password#token=x", "/verify-email#token=x", "/google#error=failed"]) {
    await page.goto("about:blank");
    await page.goto(site(customer.slug) + path);
    await checkScreen(page, path);
  }
  await page.goto(site("no-such-customer"));
  await checkScreen(page, "unknown address");
});

test("customer screens", async ({ page, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  const staff = await addStaff(page, "Teacher");
  const roles = (await call(page, "GET", "/roles")).body;
  for (const path of ["/", "/staff", "/staff/new", `/staff/${staff.id}`, "/roles", `/roles/${roles[0].id}`, "/roles/new", "/schools", "/organization", "/activity", "/account", "/missing"]) {
    await page.goto(site(customer.slug) + path);
    await checkScreen(page, path);
  }
  const dialogs: [string, string | RegExp][] = [
    ["/schools", "Add school"],
    ["/schools", /^Edit Main Campus/],
    [`/staff/${staff.id}`, "Give role"],
    [`/staff/${staff.id}`, "Cancel invitation"],
    ["/account", "Use a new phone or app"],
  ];
  for (const [path, button] of dialogs) {
    await page.goto(site(customer.slug) + path);
    await page.getByRole("button", { name: button }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await checkScreen(page, `${path} ${button}`);
  }
});

test("academic screens", async ({ page, customer }) => {
  test.setTimeout(240_000); // about 30 screens
  await signIn(page, customer.slug, customer.admin);
  await page.goto(`${site(customer.slug)}/academics`);
  await checkScreen(page, "academic setup, empty");
  await page.goto(site(customer.slug));

  const { school, year, section, classPath } = await readySchool(page);
  const ofSchool = `/academics/schools/${school.id}`;
  const yearPath = `/academics/years/${year.id}`;
  const sectionPath = `/academics/sections/${section.id}`;
  for (const path of ["/academics", yearPath, classPath, `${ofSchool}/classes`, `${ofSchool}/subjects`, sectionPath, `${yearPath}/copy`]) {
    await page.goto(site(customer.slug) + path);
    await checkScreen(page, path);
  }
  const dialogs: [string, string | RegExp][] = [
    ["/academics", "Add academic year"],
    [yearPath, "Edit academic year"],
    [`${ofSchool}/classes`, "Add board"],
    [`${ofSchool}/classes`, "Edit CBSE"],
    [`${ofSchool}/classes`, "Add classes"],
    [`${ofSchool}/classes`, "Edit Class 8"],
    [`${ofSchool}/subjects`, "Add subjects"],
    [`${ofSchool}/subjects`, "Edit English"],
    [classPath, "Add sections"],
    [classPath, /^Edit section/],
    [classPath, "Choose subjects"],
    [classPath, "Copy to other classes"],
    [classPath, "Add combination"],
    [sectionPath, "Assign: Class teacher"],
  ];
  for (const [path, button] of dialogs) {
    await page.goto(site(customer.slug) + path);
    await page.getByRole("button", { name: button }).first().click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await checkScreen(page, `${path} ${button}`);
  }

  // The confirmations, and the preview of a copy.
  await page.goto(`${site(customer.slug)}${yearPath}/copy`);
  await page.getByLabel("Name", { exact: true }).fill("Next year");
  await page.getByRole("button", { name: "Add term" }).click();
  await checkScreen(page, "copy with a term");
  await page.goto(`${site(customer.slug)}${yearPath}/copy`);
  await page.getByLabel("Name", { exact: true }).fill("Next year");
  await page.getByRole("button", { name: "Check what is copied" }).click();
  await expect(page.getByRole("heading", { name: "What Next year will contain" })).toBeVisible();
  await checkScreen(page, "copy preview");
  await page.goto(site(customer.slug) + classPath);
  await page.getByRole("button", { name: "Choose subjects" }).click();
  await page.getByLabel("English").selectOption("Not taught");
  await page.getByRole("button", { name: "Save subjects" }).click();
  await expect(page.getByRole("dialog").getByText("Removed")).toBeVisible();
  await checkScreen(page, "removing a subject");

  await page.goto(site(customer.slug));
  const planned = await must(page, "POST", `/schools/${school.id}/academic-years`, {
    name: "Planned", starts_on: day(300), ends_on: day(500),
  });
  for (const button of ["Make current", "Delete academic year"]) {
    await page.goto(`${site(customer.slug)}/academics/years/${planned.id}`);
    await page.getByRole("button", { name: button }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await checkScreen(page, button);
  }
  await page.goto(site(customer.slug));
  await must(page, "POST", `/academic-years/${planned.id}/make-current`, { version: 1, closes_year_id: year.id });
  await page.goto(site(customer.slug) + yearPath);
  await checkScreen(page, "closed year");
  await page.goto(site(customer.slug) + yearPath);
  await page.getByRole("button", { name: "Open for corrections" }).click();
  await checkScreen(page, "opening for corrections");
});

test("platform screens", async ({ platform, customer }) => {
  const found = await call(platform, "GET", `/platform/organizations?q=${customer.slug}`);
  for (const path of ["/", "/customers", "/customers/new", `/customers/${found.body.items[0].id}`, "/platform-activity"]) {
    await platform.goto(site("admin") + path);
    await checkScreen(platform, path);
  }
  await platform.goto(site("admin"));
});

/** Moves with Tab alone until a field or button with this name has the focus. */
const tabbing = (page: Page) => async (name: string | RegExp) => {
  for (let n = 0; n < 60; n++) {
    await page.keyboard.press("Tab");
    const found = await page.evaluate(() => {
      const e = document.activeElement as HTMLInputElement | null;
      return e?.labels?.[0]?.innerText || e?.getAttribute("aria-label") || e?.innerText || "";
    });
    if (typeof name === "string" ? found.trim().startsWith(name) : name.test(found)) return;
  }
  throw new Error(`cannot reach ${name} with Tab`);
};

test("signing in and adding a colleague with the keyboard alone", async ({ page, customer, isMobile }) => {
  test.skip(isMobile, "keyboard journey runs on desktop");
  const tabTo = tabbing(page);
  await page.goto(site(customer.slug));
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await tabTo("Username");
  await page.keyboard.type(customer.admin.username);
  await tabTo("Password");
  await page.keyboard.type(customer.admin.password);
  await page.keyboard.press("Enter");
  await expect(page.getByLabel("Authenticator or recovery code")).toBeFocused();
  await page.keyboard.type(mfaCode(customer.admin.secret ?? "", 1));
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: /^Hello/ })).toBeVisible();

  await tabTo("Add staff member");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Add staff member" })).toBeFocused();
  await tabTo("Full name");
  await page.keyboard.type("Meena Kumari");
  await tabTo("Username");
  await page.keyboard.type("meena");
  await tabTo("Role");
  await page.keyboard.type("Teacher");
  await tabTo("Where the role applies");
  await page.keyboard.type("Hill School, all");
  await tabTo("Add staff member");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Meena Kumari is added" })).toBeVisible();

  // A dialog keeps focus inside, closes with Escape and returns focus.
  await tabTo("Open their page");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: "Give role" })).toBeVisible();
  await tabTo("Give role");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog")).toBeVisible();
  for (let n = 0; n < 8; n++) await page.keyboard.press("Tab");
  expect(await page.evaluate(() => Boolean(document.activeElement?.closest("[role=dialog]")))).toBe(true);
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Give role" })).toBeFocused();
});

test("setting up a year and a class with the keyboard alone", async ({ page, customer, isMobile }) => {
  test.skip(isMobile, "keyboard journey runs on desktop");
  await signIn(page, customer.slug, customer.admin);
  const tabTo = tabbing(page);
  const press = async (name: string | RegExp) => {
    await tabTo(name);
    await page.keyboard.press("Enter");
  };
  const closed = () => expect(page.getByRole("dialog")).toHaveCount(0);
  const at = (heading: string) => expect(page.getByRole("heading", { name: heading, exact: true, level: 1 })).toBeFocused();

  await press("Academic setup");
  await at("Academic setup");
  await press("Add academic year");
  await expect(page.getByLabel("Name", { exact: true })).toBeFocused();
  await page.keyboard.type("2026-27");
  await tabTo("First day");
  await page.keyboard.type("01062026");
  await tabTo("Last day");
  await page.keyboard.type("31032027");
  await press("Save academic year");
  await closed();
  await press("Open academic year");
  await at("2026-27");
  await press("Make current");
  await expect(page.getByRole("dialog")).toBeVisible();
  await press("Make current");
  await closed();
  await press("Back to academic setup");
  await at("Academic setup");

  await press("Boards and classes");
  await at("Classes");
  await press("Add board");
  await expect(page.getByRole("option", { name: "CBSE" })).toBeAttached(); // loaded from the server
  await tabTo("Board");
  await page.keyboard.type("CBSE");
  await press("Add board");
  await closed();
  await press("Add classes");
  await tabTo("Class 8");
  await page.keyboard.press("Space");
  await press("Add classes");
  await closed();
  await press("Back to academic setup");
  await at("Academic setup");

  await press("Subjects of the school");
  await at("Subjects");
  await press("Add subjects");
  await tabTo("Subject names");
  await page.keyboard.type("English, Mathematics");
  await press("Add subjects");
  await closed();
  await press("Back to academic setup");
  await at("Academic setup");
  await press("Class 8");
  await at("Class 8");
  await press("Add sections");
  await tabTo("Section names");
  await page.keyboard.type("A, B");
  await press("Add sections");
  await closed();
  await press("Choose subjects");
  await tabTo("English");
  await page.keyboard.type("Compulsory");
  await press("Save subjects");
  await closed();
  await expect(page.getByRole("listitem").filter({ hasText: "English" })).toContainText("Compulsory");
  await expect(page.getByRole("link", { name: "B", exact: true })).toBeVisible();
});

test("student screens", async ({ page, customer }) => {
  test.setTimeout(300_000);
  await signIn(page, customer.slug, customer.admin);
  await page.goto(`${site(customer.slug)}/students`);
  await checkScreen(page, "no students");
  await page.goto(site(customer.slug));
  const { school, year, section } = await readySchool(page);
  const names = ["கவிதா குமார்", "मीरा शर्मा", "فاطمہ خان"];
  const children = [];
  for (const [i, full_name] of names.entries()) {
    children.push(await must(page, "POST", `/schools/${school.id}/students`, {
      full_name, born_on: `2015-06-2${i}`, gender: "female", joined_on: day(-50), campus_id: school.campuses[0].id,
      section_id: i < 2 ? section.id : null,
      guardians: [{ relationship: "mother", guardian: { full_name: `Parent ${i}`, phone: "9876543210" } }],
    }));
  }
  const [child] = children;
  await must(page, "POST", `/schools/${school.id}/consent-purposes`, { name: "Photographs", description: "Website" });
  await must(page, "POST", `/schools/${school.id}/houses`, { name: "Red" });
  const next = await must(page, "POST", `/academic-years/${year.id}/copy`, {
    name: "Next year", starts_on: day(201), ends_on: day(500), include: ["class_subjects", "sections"],
  });
  const list = `/students/sections/${section.id}`;
  const one = `/students/${child.id}`;
  for (const path of ["/students", "/students/new", one, list, "/students/import", "/students/settings",
    `${list}/promotion?to=${next.year.id}`, `/activity?about=${child.id}`]) {
    await page.goto(site(customer.slug) + path);
    await checkScreen(page, path);
  }
  const dialogs: [string, string | RegExp][] = [
    ["/students", "Download list"],
    ["/students/new", "Guardian of another child"],
    [one, "Edit details"],
    [one, "Photograph"],
    [one, "Edit Parent 0"],
    [one, "Add guardian"],
    [one, /^Subjects in/],
    [one, /^Move from/],
    [one, "Give a place"],
    [one, "Edit admission"],
    [one, "Record leaving"],
    [one, "Record: Photographs"],
    [list, "Add students to this section"],
    [list, "Give roll numbers"],
    [list, /^Roll number of/],
    [list, "Share out houses"],
    ["/students/settings", "Add purpose"],
    ["/students/settings", "Add house"],
  ];
  for (const [path, button] of dialogs) {
    await page.goto(site(customer.slug) + path);
    await page.getByRole("button", { name: button }).first().click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await checkScreen(page, `${path} ${button}`);
  }
  await page.goto(site(customer.slug) + one);
  await page.getByRole("button", { name: "Open restricted details" }).click();
  await page.getByRole("button", { name: "Edit restricted details" }).click();
  await checkScreen(page, "restricted details");
  await page.goto(`${site(customer.slug)}${list}/promotion?to=${next.year.id}`);
  await page.getByLabel("Next year for", { exact: false }).first().selectOption("Not continue");
  await page.getByRole("button", { name: "Check" }).click();
  await expect(page.getByText("Nothing is saved yet.")).toBeVisible();
  await checkScreen(page, "promotion preview");
});

test("attendance screens", async ({ page, customer }) => {
  test.setTimeout(300_000);
  await signIn(page, customer.slug, customer.admin);
  const { school, section } = await readySchool(page);
  const [child] = await addStudents(page, section, ["கவிதா குமார்", "मीरा शर्मा", "فاطمہ خان"]);
  const url = `/sections/${section.id}/attendance/${day(0)}`;
  const { students } = await must(page, "GET", url);
  const marks = students.map((s: { student_id: string }, i: number) => ({ student_id: s.student_id, status: ["absent", "late", "present"][i] }));
  await page.goto(`${site(customer.slug)}/attendance/sections/${section.id}/${day(0)}`);
  await checkScreen(page, "register, not marked");
  await page.goto(site(customer.slug));
  await must(page, "PUT", url, { version: 0, marks });
  await must(page, "PATCH", `/schools/${school.id}/attendance-settings`, { version: 0, low_percentage: 90 });
  const month = `/attendance/sections/${section.id}/month/${day(0).slice(0, 7)}`;
  for (const path of ["/attendance", `/attendance/sections/${section.id}/${day(0)}`, `/attendance/sections/${section.id}/${day(-1)}`,
    month, "/attendance/low", "/attendance/school-days", `/students/${child?.id}`]) {
    await page.goto(site(customer.slug) + path);
    await checkScreen(page, path);
  }
  const dialogs: [string, string | RegExp][] = [
    ["/attendance", /^Record call/],
    ["/attendance/school-days", "Add holiday or working day"],
    [`/students/${child?.id}`, "Record leave"],
  ];
  for (const [path, button] of dialogs) {
    await page.goto(site(customer.slug) + path);
    await page.getByRole("button", { name: button }).first().click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await checkScreen(page, `${path} ${button}`);
  }
});

test("fee screens", async ({ page, customer }) => {
  test.setTimeout(400_000);
  await signIn(page, customer.slug, customer.admin);
  await page.goto(`${site(customer.slug)}/fees`);
  await page.goto(site(customer.slug));
  const ready = await readySchool(page);
  const [child] = await addStudents(page, ready.section, ["கவிதா குமார்", "मीरा शर्मा"]);
  await page.goto(`${site(customer.slug)}/fees/setup`);
  await checkScreen(page, "empty fee setup");
  await readyFees(page, ready);
  await must(page, "POST", `/schools/${ready.school.id}/fee-heads`, { name: "Transport", applies_to: "optional" });
  await must(page, "POST", `/schools/${ready.school.id}/concession-kinds`, { name: "Scholarship" });
  await must(page, "POST", `/academic-years/${ready.year.id}/copy`, { name: "Next year", starts_on: day(201), ends_on: day(500), include: [] });
  await chargeClass(page, ready);
  const [receipt] = await must(page, "POST", "/fee-payments", {
    method: "cheque", reference: "12", received_on: day(0), payments: [{ student_id: child?.id, amount: 30_000, balance_seen: 200_000 }],
  }, { "Idempotency-Key": crypto.randomUUID() });
  const one = `/fees/students/${child?.id}`;
  for (const path of ["/fees", "/fees/setup", "/fees/charge", one, `/fees/receipts/${receipt.id}`, "/fees/requests", "/fees/overdue",
    "/fees/my-day", "/fees/reports"]) {
    await page.goto(site(customer.slug) + path);
    await checkScreen(page, path);
  }
  const dialogs: [string, string | RegExp][] = [
    ["/fees/setup", "Add kind of fee"],
    ["/fees/setup", "Edit instalments"],
    ["/fees/setup", "Edit Class 8"],
    ["/fees/setup", "Copy to another year"],
    ["/fees/setup", "Add kind of concession"],
    [one, "Collect fees"],
    [one, "Ask for a concession"],
    [one, "Add a charge"],
    [one, "Optional fees"],
    [one, "Cheque result"],
    [one, /^Ask to cancel/],
    [one, "Record a call"],
  ];
  for (const [path, button] of dialogs) {
    await page.goto(site(customer.slug) + path);
    await page.getByRole("button", { name: button }).first().click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await checkScreen(page, `${path} ${button}`);
  }
});

test("exam screens", async ({ page, customer }) => {
  test.setTimeout(400_000);
  await signIn(page, customer.slug, customer.admin);
  const ready = await readySchool(page);
  const [child] = await addStudents(page, ready.section, ["கவிதா குமார்", "मीरा शर्मा", "فاطمہ خان"]);
  for (const path of ["/exams", "/exams/setup", "/exams/timetable"]) {
    await page.goto(site(customer.slug) + path);
    await checkScreen(page, `${path}, empty`);
  }
  await page.goto(site(customer.slug));
  const scene = await readyExams(page, ready);
  const subjects = await readyPlan(page, ready, scene);
  const me = await must(page, "GET", "/me");
  for (const class_subject_id of [null, subjects[0]?.id]) {
    await must(page, "POST", `/sections/${ready.section.id}/teachers`, { user_id: me.user?.id ?? me.id, starts_on: day(-60), class_subject_id });
  }
  const papers = subjects.map((s, i) => ({ class_subject_id: s.id, on: day(10 + i), starts_at: "09:00", ends_at: "12:00", room: "Hall", title: null }));
  await must(page, "PUT", `/exams/${scene.annual.id}/timetable/${ready.item.id}`, { version: 0, papers });
  const section = `/exams/sections/${ready.section.id}`;
  const half = `${section}/exam/${scene.half.id}`;
  const sheet = `/exams/${scene.half.id}/sections/${ready.section.id}/subjects/${subjects[0]?.id}`;
  const see = async (paths: string[], when: string) => {
    for (const path of paths) {
      await page.goto(site(customer.slug) + path);
      await checkScreen(page, `${path}, ${when}`);
    }
  };
  await see([sheet, `${half}/preview`, `${half}/remarks`], "before marks");
  await page.goto(site(customer.slug) + sheet);
  await page.getByRole("textbox").first().fill("999");
  await checkScreen(page, "a mark above the maximum");
  await page.goto("about:blank");
  await page.goto(site(customer.slug));
  await fillMarks(page, ready.section.id, scene.half.id, subjects, [[80, 75], [45, 20], [null, 60]]);
  await see([sheet, `${half}/preview`, "/exams/progress"], "submitted");
  await page.goto(site(customer.slug));
  const [card] = await publish(page, ready.section.id, scene.half.id);
  const part = card.content.subjects[0].exams[0].parts[0];
  await must(page, "POST", `/report-cards/${card.id}/corrections`, { kind: "mark", part_id: part.part_id, state: "absent", value: null, reason: "Mixed up" }, { "Idempotency-Key": crypto.randomUUID() });
  await see(["/exams", "/exams/setup", `/exams/plans/${ready.year.id}/${ready.item.id}`, "/exams/progress", "/exams/corrections",
    `/exams/timetable?exam=${scene.annual.id}`, section, `${half}/preview`, `${half}/remarks`, `${half}/cards`, `${half}/results`,
    `/exams/students/${child?.id}`, `/exams/cards/${card.id}`, `/students/${child?.id}`], "published");
  const dialogs: [string, string | RegExp][] = [
    ["/exams/setup", "Add grades"],
    ["/exams/setup", "Edit Main"],
    ["/exams/setup", "Add exam"],
    ["/exams/setup", "Edit Annual"],
    ["/exams/setup", "Remove Annual"],
    ["/exams/setup", "Add area"],
    [`/exams/plans/${ready.year.id}/${ready.item.id}`, "Copy to other classes"],
    [`/exams/timetable?exam=${scene.annual.id}`, "Edit papers of Class 8"],
    [`${half}/results`, /^Correct a result of/],
  ];
  for (const [path, button] of dialogs) {
    await page.goto(site(customer.slug) + path);
    await page.getByRole("button", { name: button }).first().click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await checkScreen(page, `${path} ${button}`);
  }
});

test("screens of the parent portal and online payment", async ({ page, customer }) => {
  test.setTimeout(500_000);
  const at = (path: string) => site(customer.slug) + path;
  await page.goto(at("/letter"));
  await checkScreen(page, "letter");
  await signIn(page, customer.slug, customer.admin);
  const ready = await readySchool(page);
  const [child, other] = await addStudents(page, ready.section, ["கவிதா குமார்", "मीरा शर्मा"]);
  const scene = await readyExams(page, ready);
  const subjects = await readyPlan(page, ready, scene);
  await fillMarks(page, ready.section.id, scene.half.id, subjects, [[80, 70], [45, 50]]);
  await publish(page, ready.section.id, scene.half.id);
  await readyFees(page, ready);
  await chargeClass(page, ready);
  await page.goto(at("/fees/online/setup"));
  await checkScreen(page, "no payment account");
  await page.goto(at("/"));
  await writeNotice(page, ready.school.id);
  const key = await readyPayments(page, ready.school.id, customer.slug);
  const family = await openLetter(page, customer.slug, ready.school.id, child!.id);
  const home = `/family/${child!.id}`;
  const show = async (path: string) => {
    await family.goto(at(path));
    await checkScreen(family, path);
  };

  const [result] = await must(family, "GET", `/family/children/${child!.id}/results`);
  for (const path of ["/", "/account", home, ...["attendance", "results", `results/${result.report_card_id}`, "exams", "fees", "leave"].map((x) => `${home}/${x}`)]) {
    await show(path);
  }
  const pay = `/family/pay/${child!.id}`;
  await show(pay);
  for (const [answer, text] of [["Cancel", "not finished yet"], ["Give no answer yet", "being checked"], ["Pay", "Thank you"]] as const) {
    await family.goto(at(pay));
    await family.getByRole("button", { name: /^Pay ₹/ }).click();
    const again = family.getByRole("button", { name: "Pay all the same" });
    const provider = family.getByRole("button", { name: answer, exact: true });
    await expect(again.or(provider)).toBeVisible();
    if (await again.isVisible()) {
      await checkScreen(family, "a payment is running");
      await family.goto(at(pay));
      await family.getByRole("button", { name: /^Pay ₹/ }).click();
      await again.click();
    }
    await provider.click();
    await expect(family.getByText(text, { exact: false }).first()).toBeVisible();
    await checkScreen(family, `payment: ${text}`);
  }
  const { receipts } = await must(family, "GET", `/family/children/${child!.id}/fees`);
  await show(`${home}/receipts/${receipts[0].id}`);

  settle(key);
  const list = `/schools/${ready.school.id}/settlements`;
  await page.goto(at("/"));
  await expect.poll(async () => (await must(page, "GET", list)).items.length, { timeout: 30_000 }).toBe(1);
  const [settlement] = (await must(page, "GET", list)).items;
  const access = `/students/sections/${ready.section.id}/portal`;
  for (const path of ["/fees/online", "/fees/online/setup", "/fees/online/settlements", `/fees/online/settlements/${settlement.id}`,
    "/attendance/requests", `/students/${child!.id}/portal`, access]) {
    await page.goto(at(path));
    await checkScreen(page, path);
  }
  const dialogs: [string, string | RegExp][] = [
    ["/fees/online", /^Close:/],
    [`/students/${other!.id}/portal`, /^Give access/],
    [`/students/${child!.id}/portal`, /^Withdraw access/],
    [access, "Give access to this class"],
  ];
  for (const [path, button] of dialogs) {
    await page.goto(at(path));
    await page.getByRole("button", { name: button }).first().click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await checkScreen(page, `${path} ${button}`);
  }
});
