import type { Browser, Page } from "@playwright/test";

import { addStaff, call, expect, go, mailLink, PASSWORD, signIn, site, test } from "./support";

/** Presses a button of the open dialog and waits until the dialog has closed. */
async function finish(page: Page, button: string) {
  await page.getByRole("dialog").getByRole("button", { name: button, exact: true }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
}

async function addYear(page: Page, name: string, first: string, last: string, terms: string[][] = []) {
  await page.getByRole("button", { name: "Add academic year" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Name", { exact: true }).fill(name);
  await dialog.getByLabel("First day").first().fill(first);
  await dialog.getByLabel("Last day").first().fill(last);
  for (const [i, [term = "", from = "", to = ""]] of terms.entries()) {
    await dialog.getByRole("button", { name: "Add term" }).click();
    const row = dialog.getByRole("group", { name: `Term ${i + 1}` });
    await row.getByLabel("Term name").fill(term);
    await row.getByLabel("First day").fill(from);
    await row.getByLabel("Last day").fill(to);
  }
  await dialog.getByRole("button", { name: "Save academic year" }).click();
}

test("a school sets up a year, its classes and subjects", async ({ page, customer }) => {
  await signIn(page, customer.slug, customer.admin);

  await test.step("1. a year with two terms", async () => {
    await go(page, "Academic setup");
    await addYear(page, "2026-27", "2026-06-01", "2027-03-31", [
      ["Term 1", "2026-06-01", "2026-10-15"],
      ["Term 2", "2026-10-20", "2027-03-31"],
    ]);
    await expect(page.getByRole("heading", { name: "2026-27", exact: true })).toBeVisible();
    await addYear(page, "Overlapping", "2027-03-01", "2028-03-31");
    await expect(page.getByRole("dialog").getByRole("alert")).toContainText("2026-27");
    await page.getByRole("dialog").getByRole("button", { name: "Cancel" }).click();
    await page.getByRole("link", { name: "Open academic year" }).click();
    await page.getByRole("button", { name: "Make current" }).click();
    await finish(page, "Make current");
    await expect(page.locator(".details").getByText("Current")).toBeVisible();
    await page.getByRole("link", { name: "Back to academic setup" }).click();
  });

  await test.step("2. classes, boards and sections", async () => {
    await page.getByRole("link", { name: "Boards and classes" }).click();
    await page.getByRole("button", { name: "Add board" }).click();
    await page.getByLabel("Board", { exact: true }).selectOption({ label: "CBSE" });
    await finish(page, "Add board");
    await page.getByRole("button", { name: "Add classes" }).click();
    for (const name of ["Class 8", "Class 9", "Class 11"]) {
      await page.getByRole("dialog").getByText(name, { exact: true }).click();
    }
    await expect(page.getByRole("dialog").getByLabel("Board")).toHaveCount(0);
    await finish(page, "Add classes");
    await page.getByRole("button", { name: "Add board" }).click();
    await page.getByLabel("Board", { exact: true }).selectOption({ label: "Cambridge International" });
    await finish(page, "Add board");
    await page.getByRole("button", { name: "Add classes" }).click();
    await page.getByLabel("Board", { exact: true }).selectOption({ label: "Cambridge International" });
    await page.getByLabel("Other classes").fill("Class 8");
    await finish(page, "Add classes");
    await expect(page.getByText("Class 8, CBSE")).toBeVisible();
    await expect(page.getByText("Class 8, Cambridge International")).toBeVisible();
    await page.getByRole("button", { name: "Move Class 9, CBSE up" }).click();
    await expect(page.getByRole("listitem").filter({ hasText: "Class" }).first()).toContainText("Class 9");

    await page.getByRole("link", { name: "Back to academic setup" }).click();
    await page.getByRole("link", { name: "Class 8, CBSE" }).click();
    await page.getByRole("button", { name: "Add sections" }).click();
    await page.getByLabel("Section names").fill("A, B, C");
    await page.getByLabel("Seats").fill("40");
    await page.getByLabel("Medium of instruction").fill("English");
    await finish(page, "Add sections");
    await expect(page.getByText("40 seats, English")).toHaveCount(3);
  });

  await test.step("3. subjects", async () => {
    await page.getByRole("link", { name: "Back to academic setup" }).click();
    await page.getByRole("link", { name: "Subjects of the school" }).click();
    await page.getByRole("button", { name: "Add subjects" }).click();
    await page.getByLabel("Subject names").fill("English, Mathematics, Physics, Music");
    await finish(page, "Add subjects");
    await page.getByRole("link", { name: "Back to academic setup" }).click();
    await page.getByRole("link", { name: "Class 8, CBSE" }).click();
    await page.getByRole("button", { name: "Choose subjects" }).click();
    await page.getByLabel("English").selectOption("Compulsory");
    await page.getByLabel("Mathematics").selectOption("Compulsory");
    await page.getByLabel("Music").selectOption("Optional");
    await finish(page, "Save subjects");
    await page.getByRole("button", { name: "Copy to other classes" }).click();
    await page.getByRole("dialog").getByText("Class 9, CBSE").click();
    await page.getByRole("dialog").getByText("Class 11, CBSE").click();
    await page.getByRole("button", { name: "Check changes" }).click();
    await expect(page.getByRole("dialog").getByText("English, Mathematics, Music")).toHaveCount(2);
    await finish(page, "Copy to other classes");
    await page.getByRole("link", { name: "Back to academic setup" }).click();
    await page.getByRole("link", { name: "Class 11, CBSE" }).click();
    await page.getByRole("button", { name: "Add combination" }).click();
    await page.getByLabel("Combination name").fill("Science with Mathematics");
    await page.getByRole("dialog").getByText("English", { exact: true }).click();
    await page.getByRole("dialog").getByText("Mathematics", { exact: true }).click();
    await finish(page, "Save combination");
    await expect(page.getByText("Science with Mathematics")).toBeVisible();
  });
});

/** A member of staff who has accepted the invitation and signs in on their own device. */
async function activeStaff(page: Page, browser: Browser, slug: string, role: string) {
  const person = await addStaff(page, role);
  const link = await mailLink(person.email, "invitation");
  const own = await (await browser.newContext()).newPage();
  await own.goto(site(slug));
  const token = link.split("token=")[1];
  const accepted = await call(own, "POST", "/auth/invitations/accept", { token, new_password: PASSWORD });
  expect(accepted.status).toBeLessThan(300);
  await own.goto(site(slug));
  await expect(own.getByRole("heading", { name: /^Hello/ })).toBeVisible();
  return { ...person, page: own };
}

async function must(page: Page, method: string, path: string, body?: unknown) {
  const answer = await call(page, method, path, body);
  expect(answer.status, `${method} ${path}: ${JSON.stringify(answer.body)}`).toBeLessThan(300);
  return answer.body;
}

/** A date near today, as the API writes it. */
const day = (offset: number) => {
  const date = new Date();
  date.setDate(date.getDate() + offset);
  return date.toLocaleDateString("sv-SE");
};

/** A current year with Class 8, English and Mathematics, and section A. */
async function readySchool(page: Page) {
  const [school] = await must(page, "GET", "/schools");
  const url = `/schools/${school.id}`;
  const year = await must(page, "POST", `${url}/academic-years`, {
    name: "This year", starts_on: day(-100), ends_on: day(200),
  });
  await must(page, "POST", `/academic-years/${year.id}/make-current`, { version: 1, closes_year_id: null });
  await must(page, "POST", `${url}/boards`, { name: "CBSE" });
  const [item] = await must(page, "POST", `${url}/classes`, { names: ["Class 8"] });
  const subjects = await must(page, "POST", `${url}/subjects`, {
    subjects: [{ name: "English" }, { name: "Mathematics" }],
  });
  const inYear = `/academic-years/${year.id}/classes/${item.id}`;
  await must(page, "PUT", `${inYear}/subjects`, {
    version: 0,
    subjects: subjects.map((s: { id: string }) => ({ subject_id: s.id, requirement: "compulsory" })),
  });
  const [section] = await must(page, "POST", `/academic-years/${year.id}/sections`, {
    class_id: item.id, campus_id: school.campuses[0].id, sections: [{ name: "A" }],
  });
  return { school, year, item, section, classPath: `/academics/years/${year.id}/classes/${item.id}` };
}

async function assign(page: Page, work: string, person: { full_name: string }) {
  await page.getByRole("button", { name: `Assign: ${work}` }).click();
  await page.getByLabel("Find staff").fill(person.full_name);
  const option = page.getByLabel("Teacher", { exact: true }).locator("option", { hasText: person.full_name });
  await expect(option).toHaveCount(1);
  await page.getByLabel("Teacher", { exact: true }).selectOption({ index: 1 });
  await finish(page, "Assign");
}

test("a principal assigns teachers, who see their own work", async ({ page, browser, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  const { classPath } = await readySchool(page);
  const principal = await activeStaff(page, browser, customer.slug, "Principal");
  const banu = await activeStaff(page, browser, customer.slug, "Teacher");
  const chitra = await activeStaff(page, browser, customer.slug, "Teacher");

  const desk = principal.page;
  await go(desk, "Academic setup");
  await desk.getByRole("link", { name: "Class 8 A" }).click();
  await expect(desk.getByText("Needs a teacher")).toHaveCount(3);
  await assign(desk, "Class teacher", banu);
  await assign(desk, "English", chitra);
  await expect(desk.getByText("Needs a teacher")).toHaveCount(1);

  await chitra.page.reload();
  const mine = chitra.page.locator("section", {
    has: chitra.page.getByRole("heading", { name: "Your classes" }),
  });
  await expect(mine.getByRole("listitem")).toHaveCount(1);
  await expect(mine.getByRole("listitem")).toContainText("English");
  await mine.getByRole("link", { name: "Class 8 A" }).click();
  await expect(chitra.page.getByRole("heading", { name: "Class 8 A" })).toBeVisible();
  await expect(chitra.page.getByText(banu.full_name)).toHaveCount(0);

  // The administrator removes a taught subject and is told whom it affects.
  await page.goto(site(customer.slug) + classPath);
  await page.getByRole("button", { name: "Choose subjects" }).click();
  await page.getByLabel("English").selectOption("Not taught");
  await page.getByRole("dialog").getByRole("button", { name: "Save subjects" }).click();
  await expect(page.getByRole("dialog").getByText(`${chitra.full_name}, English, section A`)).toBeVisible();
  await page.getByRole("dialog").getByRole("button", { name: "Back" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Cancel" }).click();

  // An inactive account stops counting at once.
  await must(page, "POST", `/users/${chitra.id}/deactivate`);
  await desk.reload();
  await expect(desk.getByText("Has no effect")).toBeVisible();
  await expect(desk.getByText("Needs a teacher")).toHaveCount(2);
});
