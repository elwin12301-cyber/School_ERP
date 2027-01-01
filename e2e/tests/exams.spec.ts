import type { Page } from "@playwright/test";

import { addStudents, day, expect, fillMarks, go, must, publish, readyExams, readyPlan, readySchool, signIn, site, staffPage, test } from "./support";

const shot = (page: Page, name: string) =>
  process.env.SHOTS ? page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage: true }) : Promise.resolve();

async function finish(page: Page, button: string | RegExp) {
  await page.getByRole("dialog").getByRole("button", { name: button }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
}
const press = (page: Page, name: string | RegExp) => page.getByRole("button", { name, exact: typeof name === "string" }).first().click();
const row = (page: Page, text: string | RegExp) => page.getByRole("listitem").filter({ hasText: text });
const mark = (page: Page, part: string, name: string) => page.getByLabel(`${part}, ${name}`, { exact: true });

test("setting up exams and the plan of a class", async ({ page, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  const { school, year } = await readySchool(page);
  const [other] = await must(page, "POST", `/schools/${school.id}/classes`, { names: ["Class 9"] });
  const subjects = await must(page, "GET", `/schools/${school.id}/subjects`);
  await must(page, "PUT", `/academic-years/${year.id}/classes/${other.id}/subjects`, {
    version: 0, subjects: [{ subject_id: subjects.find((s: { name: string }) => s.name === "English").id, requirement: "compulsory" }],
  });
  await go(page, "Exams");
  await page.getByRole("link", { name: "Exam setup" }).click();
  await test.step("grades, an area and the exams", async () => {
    await press(page, "Add grades");
    await page.getByLabel("Name", { exact: true }).fill("Main");
    await finish(page, "Save");
    await press(page, "Add grades");
    await page.getByLabel("Name", { exact: true }).fill("Areas");
    await page.getByLabel("Used for").selectOption({ index: 1 });
    await finish(page, "Save");
    await press(page, "Add area");
    await page.getByLabel("Name", { exact: true }).fill("Discipline");
    await finish(page, "Save");
    for (const [name, from, to] of [["Half-yearly", -30, -20], ["Annual", 10, 20]] as const) {
      await press(page, "Add exam");
      await page.getByLabel("Name", { exact: true }).fill(name);
      await page.getByLabel("First day").fill(day(from));
      await page.getByLabel("Last day").fill(day(to));
      await finish(page, "Save");
      await expect(row(page, name)).toBeVisible();
    }
    await shot(page, "exam-setup");
  });
  await test.step("a plan with a practical part, and a copy", async () => {
    await page.getByRole("link", { name: "Plan for Class 8" }).click();
    const half = page.getByRole("group", { name: "Mathematics in Half-yearly" });
    await page.getByLabel("Weight of Half-yearly in the year").fill("30");
    await expect(page.getByText("The weights add up to 80.")).toBeVisible();
    await page.getByLabel("Weight of Half-yearly in the year").fill("50");
    await half.getByRole("button", { name: "Add part to Mathematics" }).click();
    await half.getByLabel("Out of").nth(0).fill("80");
    await half.getByLabel("Pass mark").nth(0).fill("26");
    await half.getByLabel("Out of").nth(1).fill("20");
    await page.getByText("Discipline").click();
    await press(page, "Use the same parts as Half-yearly");
    await expect(page.getByRole("group", { name: "Mathematics in Annual" }).getByLabel("Out of").nth(1)).toHaveValue("20");
    await shot(page, "exam-plan");
    await press(page, "Save plan");
    await press(page, "Copy to other classes");
    await page.getByRole("dialog").getByText("Class 9").click();
    await press(page, "Check");
    await expect(page.getByRole("dialog").getByText("Mathematics", { exact: false })).toBeVisible();
    await shot(page, "exam-copy");
    await finish(page, "Copy now");
    await page.goto(`${site(customer.slug)}/exams/plans/${year.id}/${other.id}`);
    await expect(page.getByLabel("Weight of Annual in the year")).toHaveValue("50");
  });
});

test("from marks to a revised report card", async ({ page, customer }) => {
  test.setTimeout(240_000);
  await signIn(page, customer.slug, customer.admin);
  const ready = await readySchool(page);
  await addStudents(page, ready.section, ["Anu Rao", "Bala Iyer", "Chitra Das"]);
  const scene = await readyExams(page, ready);
  const subjects = await readyPlan(page, ready, scene);
  const [english, maths] = ["English", "Mathematics"].map((n) => subjects.find((s) => s.name === n)!);
  const { page: teacher, id: teacherId } = await staffPage(page, customer.slug, "Teacher");
  const { page: principal } = await staffPage(page, customer.slug, "Principal");
  for (const class_subject_id of [null, maths!.id]) {
    await must(page, "POST", `/sections/${ready.section.id}/teachers`, { user_id: teacherId, starts_on: day(-60), class_subject_id });
  }
  await fillMarks(page, ready.section.id, scene.half.id, [english!], [[80], [45], [61]]);
  const at = (path: string) => `${site(customer.slug)}/exams${path}`;
  const period = `/sections/${ready.section.id}/exam/${scene.half.id}`;

  await test.step("the teacher enters marks, loses the connection once, and submits", async () => {
    await teacher.goto(site(customer.slug));
    await go(teacher, "Exams");
    await shot(teacher, "exam-teacher");
    await teacher.getByRole("link", { name: /^Mathematics/ }).first().click();
    await mark(teacher, "Theory", "Anu Rao").fill("95");
    await expect(teacher.getByText("At most 80.")).toBeVisible();
    await mark(teacher, "Theory", "Anu Rao").fill("64.5");
    await mark(teacher, "Practical", "Anu Rao").fill("18");
    await mark(teacher, "Theory", "Bala Iyer").fill("20");
    await mark(teacher, "Practical", "Bala Iyer").fill("15");
    await teacher.getByLabel("Marks or absent, Chitra Das").selectOption("Absent");
    await expect(mark(teacher, "Theory", "Chitra Das")).toHaveValue("A");
    await shot(teacher, "exam-marks");
    await teacher.route("**/marks", (route) => route.abort());
    await press(teacher, "Save marks");
    await expect(teacher.getByRole("alert")).toBeVisible();
    await expect(mark(teacher, "Theory", "Anu Rao")).toHaveValue("64.5");
    await teacher.unroute("**/marks");
    await press(teacher, "Submit marks");
    await finish(teacher, "Submit marks");
    await expect(mark(teacher, "Theory", "Anu Rao")).toHaveCount(0);
    await expect(teacher.getByRole("cell", { name: "64.5" })).toBeVisible();
  });

  await test.step("grades and remarks from the class teacher", async () => {
    await teacher.goto(at(""));
    await teacher.getByRole("link", { name: "Results and remarks" }).click();
    await teacher.getByRole("link", { name: "Grades and remarks" }).first().click();
    const anu = teacher.getByRole("group", { name: /Anu Rao/ });
    await anu.getByLabel("Discipline").selectOption("Good");
    await anu.getByLabel("Remark").fill("Reads with care.");
    await shot(teacher, "exam-remarks");
    await press(teacher, "Save");
    await expect(teacher.getByText("Everything is saved.")).toBeVisible();
  });

  await test.step("the principal sends one sheet back, checks and publishes", async () => {
    await principal.goto(at("/progress"));
    await expect(principal.getByText("2 of 2 mark sheets submitted")).toBeVisible();
    await shot(principal, "exam-progress");
    await principal.getByRole("link", { name: /^Mathematics/ }).click();
    await press(principal, "Send back");
    await principal.getByLabel("Reason").fill("Check Bala");
    await finish(principal, "Send back");
    await principal.goto(at(`${period}/preview`));
    await expect(principal.getByText("These mark sheets must be submitted first.")).toBeVisible();
    await expect(principal.getByRole("button", { name: /^Publish/ })).toBeDisabled();
    await teacher.goto(at(""));
    await expect(teacher.getByText("Sent back")).toBeVisible();
    await teacher.getByRole("link", { name: /^Mathematics/ }).first().click();
    await expect(teacher.getByText("Sent back to you: Check Bala")).toBeVisible();
    await press(teacher, "Submit marks");
    await finish(teacher, "Submit marks");
    await principal.reload();
    await expect(principal.getByText("1 of 3 students passed.")).toBeVisible();
    await principal.getByText("How the result of Bala Iyer was worked out").click();
    await shot(principal, "exam-preview");
    await press(principal, "Publish 3 results");
    await finish(principal, "Publish");
    await expect(principal.getByText("Everyone in this section already has this result.")).toBeVisible();
  });

  await test.step("report cards and the result sheet", async () => {
    await principal.goto(at(`${period}/cards`));
    const anu = principal.getByRole("article", { name: /Anu Rao/ });
    await expect(anu).toContainText("64.5 / 80");
    await expect(anu).toContainText("Reads with care.");
    await shot(principal, "exam-cards");
    if (process.env.SHOTS && !test.info().project.use.isMobile) await principal.pdf({ path: `${process.env.SHOTS}/cards.pdf`, format: "A4" });
    await principal.goto(at(`${period}/results`));
    await expect(principal.getByRole("row", { name: /Anu Rao/ })).toContainText("80% A");
    await shot(principal, "exam-results");
    const saved = principal.waitForEvent("download");
    await press(principal, /^Download/);
    expect((await saved).suggestedFilename()).toMatch(/\.xlsx$/);
  });

  await test.step("a correction needs a second person, and gives a revised card", async () => {
    await teacher.goto(at(`${period}/cards`));
    await press(teacher, "Correct a result of Bala Iyer");
    const dialog = teacher.getByRole("dialog");
    await dialog.getByLabel("What is wrong").selectOption("Mathematics, Half-yearly, Theory");
    await dialog.getByLabel("Correct mark, out of 80").fill("30");
    await dialog.getByLabel("Reason").fill("Page 4 was not counted");
    await shot(teacher, "exam-correction");
    await finish(teacher, "Send for approval");
    await teacher.goto(at("/corrections"));
    await expect(teacher.getByRole("button", { name: /^Decide/ })).toHaveCount(0);
    await principal.goto(at(""));
    await expect(principal.getByText("1 correction is waiting for your decision.")).toBeVisible();
    await principal.getByRole("link", { name: "See corrections" }).click();
    await shot(principal, "exam-corrections");
    await press(principal, /^Decide/);
    await finish(principal, "Approve");
    await principal.goto(at(`${period}/cards`));
    const bala = principal.getByRole("article", { name: /Bala Iyer/ });
    await expect(bala).toContainText("30 / 80");
    await expect(bala).toContainText("Revised on");
  });
  await teacher.context().close();
  await principal.context().close();
});

test("planning an exam timetable", async ({ page, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  const ready = await readySchool(page);
  await readyExams(page, ready);
  await page.goto(`${site(customer.slug)}/exams/timetable`);
  await page.getByLabel("Exam", { exact: true }).selectOption("Annual");
  await press(page, "Edit papers of Class 8");
  const papers = page.getByRole("dialog").getByRole("group", { name: /^Paper \d/ });
  await papers.nth(0).getByLabel("Date").fill(day(10));
  await papers.nth(1).getByLabel("Date").fill(day(10));
  await press(page, "Save papers");
  await expect(page.getByRole("dialog").getByRole("alert")).toBeVisible();
  await papers.nth(1).getByLabel("Date").fill(day(12));
  await papers.nth(1).getByLabel("Room").fill("Hall");
  await shot(page, "exam-papers");
  await finish(page, "Save papers");
  await expect(row(page, "Mathematics")).toContainText("Room Hall");
  await shot(page, "exam-timetable");
});

test("entering and submitting marks with the keyboard alone", async ({ page, customer, isMobile }) => {
  test.skip(isMobile, "phones have no Tab key");
  await signIn(page, customer.slug, customer.admin);
  const ready = await readySchool(page);
  await addStudents(page, ready.section, ["Anu Rao", "Bala Iyer"]);
  const scene = await readyExams(page, ready);
  const subjects = await readyPlan(page, ready, scene);
  const english = subjects.find((s) => s.name === "English")!;
  await page.goto(`${site(customer.slug)}/exams/${scene.half.id}/sections/${ready.section.id}/subjects/${english.id}`);
  const tabTo = async (target: ReturnType<Page["locator"]>) => {
    await expect(target).toBeVisible();
    for (let i = 0; i < 60 && !(await target.evaluate((e) => e === document.activeElement)); i++) await page.keyboard.press("Tab");
    await expect(target).toBeFocused();
  };
  await tabTo(mark(page, "Theory", "Anu Rao"));
  await page.keyboard.type("71");
  await page.keyboard.press("Enter");
  await page.keyboard.type("a");
  await tabTo(page.getByRole("button", { name: "Save marks" }));
  await page.keyboard.press("Enter");
  await expect(page.getByText("Every student has marks. You can submit.")).toBeVisible();
  await tabTo(page.getByRole("button", { name: "Submit marks" }));
  await page.keyboard.press("Enter");
  await tabTo(page.getByRole("dialog").getByRole("button", { name: "Submit marks" }));
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByRole("cell", { name: "71" })).toBeVisible();
  await fillMarks(page, ready.section.id, scene.half.id, subjects.filter((s) => s !== english), [[50], [60]]);
  expect(await publish(page, ready.section.id, scene.half.id)).toHaveLength(2);
});
