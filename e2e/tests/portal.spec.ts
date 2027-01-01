import type { Page } from "@playwright/test";

import { addStudents, chargeClass, day, expect, fillMarks, must, openLetter, PASSWORD, publish, readyExams, readyFees, readyPlan, readySchool, signIn, site, staffPage, test, writeNotice } from "./support";

const shot = (page: Page, name: string) =>
  process.env.SHOTS ? page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage: true }) : Promise.resolve();

const press = (page: Page, name: string | RegExp) => page.getByRole("button", { name, exact: typeof name === "string" }).first().click();
async function finish(page: Page, button: string | RegExp) {
  await page.getByRole("dialog").getByRole("button", { name: button }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
}
const open = (page: Page, tab: string) => page.getByRole("navigation", { name: /^Pages about/ }).getByRole("link", { name: tab }).click();

test("from the privacy notice to a guardian who sees the child", async ({ page, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  const ready = await readySchool(page);
  const [anu] = await addStudents(page, ready.section, ["Anu Rao", "Bala Iyer"]);
  const at = (path: string) => site(customer.slug) + path;
  const guardian = await (await page.context().browser()!.newContext()).newPage();
  let code = "";

  await test.step("without a notice nobody gets access", async () => {
    await page.goto(at(`/students/${anu!.id}`));
    await page.getByRole("link", { name: "Portal access" }).click();
    await press(page, "Give access: Parent 0");
    await finishRefused(page);
    await page.getByRole("dialog").getByRole("link", { name: "Privacy notice for families" }).click();
    await page.getByLabel("Notice", { exact: true }).fill("We keep what we need to teach your child.\n\nAsk the office about it.");
    await press(page, "Save notice");
    await expect(page.getByText(/^Version 1/)).toBeVisible();
    await shot(page, "portal-notice");
  });

  await test.step("access for the class, and letters", async () => {
    await page.goto(at(`/students/sections/${ready.section.id}`));
    await page.getByRole("link", { name: "Portal access" }).click();
    await press(page, "Give access to this class");
    await press(page, "Continue");
    await expect(page.getByText("2 guardians will get access.")).toBeVisible();
    await shot(page, "portal-class");
    await finish(page, "Give access");
    await expect(page.getByText(/2 have not opened their letter/)).toBeVisible();
    await press(page, "Make 2 letters");
    const letter = page.getByRole("article", { name: "Letter for Parent 0" });
    await expect(letter).toContainText("Anu");
    await expect(letter).not.toContainText("Rao");
    code = (await letter.getByRole("status").textContent()) ?? "";
    await shot(page, "portal-letters");
  });

  await test.step("the guardian opens the letter", async () => {
    await guardian.goto(at("/"));
    await guardian.getByRole("link", { name: "I have a letter from the school" }).click();
    await guardian.getByLabel("Code from the letter").fill(code);
    await guardian.getByLabel("Last 4 digits of your phone number").fill("9999");
    await press(guardian, "Continue");
    await expect(guardian.getByRole("alert")).toBeVisible();
    await guardian.getByLabel("Last 4 digits of your phone number").fill("0000");
    await shot(guardian, "portal-open-letter");
    await press(guardian, "Continue");
    await expect(guardian.getByRole("heading", { name: "Hello, Parent 0" })).toBeVisible();
    await guardian.getByLabel("New password").fill(PASSWORD);
    await shot(guardian, "portal-password");
    await press(guardian, "Save and open the portal");
    await expect(guardian.getByText("Ask the office about it.")).toBeVisible();
    await shot(guardian, "portal-read-notice");
    await press(guardian, "Continue to the portal");
    await expect(guardian.getByRole("heading", { name: "Anu Rao" })).toBeVisible();
    await expect(guardian.getByText("Bala")).toHaveCount(0);
  });

  await test.step("withdrawing works at once", async () => {
    await page.goto(at(`/students/${anu!.id}/portal`));
    await expect(page.getByText(/last signed in/)).toBeVisible();
    await shot(page, "portal-student");
    await press(page, "Withdraw access: Parent 0");
    await finish(page, "Withdraw");
    await expect(page.getByText("Withdrawn", { exact: true })).toBeVisible();
    await guardian.reload();
    await expect(guardian.getByRole("heading", { name: "Sign in" })).toBeVisible();
  });
});

async function finishRefused(page: Page) {
  await page.getByRole("dialog").getByRole("button", { name: "Give access" }).click();
  await expect(page.getByRole("dialog").getByRole("alert")).toContainText("Write the privacy notice");
}

test("a family follows attendance, results, exams, fees and leave", async ({ page, customer }) => {
  test.setTimeout(240_000);
  await signIn(page, customer.slug, customer.admin);
  const ready = await readySchool(page);
  const [anu] = await addStudents(page, ready.section, ["Anu Rao", "Bala Iyer"]);
  const scene = await readyExams(page, ready);
  const subjects = await readyPlan(page, ready, scene);
  await fillMarks(page, ready.section.id, scene.half.id, subjects, [[80, 70], [45, 50]]);
  await readyFees(page, ready);
  await chargeClass(page, ready);
  await writeNotice(page, ready.school.id);
  const family = await openLetter(page, customer.slug, ready.school.id, anu!.id);
  const { page: principal } = await staffPage(page, customer.slug, "Principal");

  await test.step("published results stay hidden until their time", async () => {
    await principal.goto(`${site(customer.slug)}/exams/sections/${ready.section.id}/exam/${scene.half.id}/preview`);
    await press(principal, /^Publish/);
    await principal.getByLabel("Families see the results from").fill(`${day(2)}T09:00`);
    await finish(principal, "Publish");
    await family.goto(site(customer.slug));
    await expect(family.getByRole("heading", { name: "Anu Rao" })).toBeVisible();
    await open(family, "Results");
    await expect(family.getByText("No results yet")).toBeVisible();
    await principal.goto(`${site(customer.slug)}/exams/sections/${ready.section.id}`);
    await expect(principal.getByText(/^Families see this from/)).toBeVisible();
    await shot(principal, "portal-release");
    await press(principal, "Change time");
    await finish(principal, "Show now");
    await family.reload();
    await family.getByRole("link", { name: /^Half-yearly/ }).click();
    await expect(family.getByRole("article")).toContainText("80 / 100");
    const file = family.waitForEvent("download");
    await press(family, "Save as PDF");
    expect((await file).suggestedFilename()).toMatch(/\.pdf$/);
    await shot(family, "family-card");
  });

  await test.step("attendance, exams and fees", async () => {
    await open(family, "Overview");
    await expect(family.getByText("₹2,000.00 to pay, ₹1,000.00 of it overdue")).toBeVisible();
    await shot(family, "family-overview");
    await open(family, "Attendance");
    await expect(family.getByText("This school year")).toBeVisible();
    await press(family, "Earlier month");
    await shot(family, "family-attendance");
    await open(family, "Exams");
    await expect(family.getByText("No exams planned")).toBeVisible();
    await open(family, "Fees");
    await expect(family.getByText("Tuition, Term 1")).toBeVisible();
    await expect(family.getByText("Please pay at the school office.")).toBeVisible();
    await shot(family, "family-fees");
  });

  await test.step("leave is asked for, and the school answers", async () => {
    await open(family, "Leave");
    await family.getByLabel("Kind of reason").selectOption("Travel");
    await family.getByLabel("Note").fill("A wedding");
    await press(family, "Send request");
    await expect(family.getByText("Travel, A wedding")).toBeVisible();
    await principal.goto(`${site(customer.slug)}/attendance/requests`);
    await shot(principal, "leave-requests");
    await press(principal, "Leave for Anu Rao");
    await principal.getByLabel("Answer to the guardian").fill("Have a good journey");
    await shot(principal, "leave-decide");
    await finish(principal, "Accept and record leave");
    await family.reload();
    await expect(family.getByText("The school: Have a good journey")).toBeVisible();
    await shot(family, "family-leave");
  });
});
