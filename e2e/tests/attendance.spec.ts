import type { Page } from "@playwright/test";

import { addStudents, day, expect, go, must, readySchool, signIn, site, staffPage, test } from "./support";

const shot = (page: Page, name: string) =>
  process.env.SHOTS ? page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage: true }) : Promise.resolve();

async function finish(page: Page, button: string) {
  await page.getByRole("dialog").getByRole("button", { name: button, exact: true }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
}

const choose = (page: Page, name: string, status: string) =>
  page.getByRole("group", { name: `Attendance of ${name}` }).getByRole("radio", { name: status, exact: true }).check();
const chosen = (page: Page, name: string, status: string) =>
  expect(page.getByRole("group", { name: `Attendance of ${name}` }).getByRole("radio", { name: status, exact: true })).toBeChecked();

test("a class teacher marks, the office follows up", async ({ page, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  const { section, year, item, school } = await readySchool(page);
  await must(page, "POST", `/academic-years/${year.id}/sections`, {
    class_id: item.id, campus_id: school.campuses[0].id, sections: [{ name: "B" }],
  });
  await addStudents(page, section, ["Anu Rao", "Bala Iyer", "Chitra Das"]);
  const teacher = await staffPage(page, customer.slug, "Teacher");
  await must(page, "POST", `/sections/${section.id}/teachers`, { user_id: teacher.id, starts_on: day(-1) });
  const own = teacher.page;
  const today = new RegExp(`/sections/${section.id}/attendance/${day(0)}$`);

  await test.step("1. only the exceptions are touched", async () => {
    await own.goto(site(customer.slug));
    await own.getByRole("link", { name: "Mark attendance" }).click();
    await chosen(own, "Anu Rao", "Present");
    await choose(own, "Bala Iyer", "Absent");
    await choose(own, "Chitra Das", "Late");
    await own.getByLabel("Arrival time of Chitra Das").fill("09:20");
    await expect(own.getByText("Present 1, Absent 1, Late 1")).toBeVisible();
    await shot(own, "register");
  });

  await test.step("1. the connection breaks after the server has saved", async () => {
    await own.route(today, async (route) => {
      if (route.request().method() !== "PUT") return route.continue();
      // The server saves it, but the answer never arrives. Node cannot look up *.localhost itself.
      const { host } = new URL(route.request().url());
      const url = route.request().url().replace(host, "127.0.0.1:8080");
      const answer = await route.fetch({ url, headers: { ...(await route.request().allHeaders()), host } });
      expect(answer.status()).toBe(200);
      await route.abort();
    });
    await own.getByRole("button", { name: "Save attendance" }).click();
    await expect(own.getByText("Your marks are still here. Save again.")).toBeVisible();
    await chosen(own, "Bala Iyer", "Absent");
    await own.unroute(today);
    await own.getByRole("button", { name: /^Save/ }).click();
    await expect(own.getByRole("status").getByText("Attendance was saved")).toBeVisible();
    await expect(own.getByRole("heading", { name: "Changes" })).toHaveCount(0);
  });

  await test.step("3. the office sees the unmarked section and calls", async () => {
    await go(page, "Attendance");
    await expect(page.getByText("1 section is not marked.")).toBeVisible();
    const absence = page.getByRole("listitem").filter({ hasText: "Bala Iyer" });
    await expect(absence).toContainText("+919000000001");
    await shot(page, "today");
    await page.getByRole("button", { name: "Record call: Bala Iyer" }).click();
    await page.getByLabel("Kind of reason").selectOption("Travel");
    await finish(page, "Save call");
    await expect(absence).toContainText("Reached");
  });

  await test.step("5. leave explains the absence", async () => {
    await page.getByRole("link", { name: "Bala Iyer" }).click();
    await page.getByRole("button", { name: "Record leave" }).click();
    await expect(page.getByLabel("Asked by")).toHaveValue("Parent 1");
    await page.getByRole("dialog").getByLabel("Last day").fill(day(2));
    await finish(page, "Save leave");
    await expect(page.getByText("asked by Parent 1")).toBeVisible();
    await own.reload();
    await chosen(own, "Bala Iyer", "Leave");
  });

  await test.step("4. yesterday can be corrected only with a reason", async () => {
    await own.getByRole("link", { name: "Day before" }).click();
    await expect(own.getByText("This day was not marked.")).toBeVisible();
    await page.goto(`${site(customer.slug)}/attendance/sections/${section.id}/${day(-1)}`);
    await choose(page, "Anu Rao", "Half day");
    await page.getByLabel("Reason").fill("The teacher was away");
    await page.getByRole("button", { name: "Save attendance" }).click();
    await expect(page.getByText("Anu Rao: Not marked changed to Half day")).toBeVisible();
  });

  await test.step("6. month, percentage and low attendance", async () => {
    await page.goto(`${site(customer.slug)}/attendance/sections/${section.id}/month/${day(0).slice(0, 7)}`);
    await expect(page.getByRole("row").filter({ hasText: "Chitra Das" })).toContainText("(100%)");
    await shot(page, "month");
    const saved = page.waitForEvent("download");
    await page.getByRole("button", { name: "Download" }).click();
    expect((await saved).suggestedFilename()).toMatch(/^attendance-.*xlsx$/);
    await page.goto(`${site(customer.slug)}/attendance/school-days`);
    await page.getByLabel("List students below this percentage").fill("80");
    await page.getByRole("button", { name: "Save rules" }).click();
    await expect(page.getByText("The rules were saved")).toBeVisible();
    await page.getByRole("link", { name: "Back to attendance" }).click();
    await page.getByRole("link", { name: "Low attendance" }).click();
    await expect(page.getByRole("listitem").filter({ hasText: "Anu Rao" })).toContainText("1.5 of 2 days (75%)");
  });
  await own.context().close();
});

test("days off and holidays", async ({ page, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  const { section } = await readySchool(page);
  await addStudents(page, section, ["Anu Rao"]);
  const register = `${site(customer.slug)}/attendance/sections/${section.id}/${day(0)}`;
  await page.goto(register);
  await page.getByRole("button", { name: "Save attendance" }).click();
  await expect(page.getByRole("button", { name: "Save changes" })).toBeVisible();

  await page.goto(`${site(customer.slug)}/attendance/school-days`);
  await expect(page.getByText("Set the weekly days off first.")).toBeVisible();
  await shot(page, "school-days");
  await page.getByRole("button", { name: "Add holiday or working day" }).click();
  await page.getByLabel("Name", { exact: true }).fill("Festival");
  await page.getByLabel("First day").fill(day(0));
  await page.getByRole("dialog").getByRole("button", { name: "Save day" }).click();
  await expect(page.getByText("1 register is already marked on these days.")).toBeVisible();
  await finish(page, "Save day");
  await page.goto(register);
  await expect(page.getByText("No school: Festival.")).toBeVisible();
  await expect(page.getByRole("button", { name: /^Save/ })).toHaveCount(0);

  await page.goto(`${site(customer.slug)}/attendance/school-days`);
  const weekday = new Date(`${day(-1)}T00:00:00Z`).toLocaleDateString("en", { weekday: "long", timeZone: "UTC" });
  await page.getByText(weekday, { exact: true }).click();
  await page.getByRole("button", { name: "Save weekly days off" }).click();
  await expect(page.getByText("The school days were saved")).toBeVisible();
  await page.goto(register.replace(day(0), day(-1)));
  await expect(page.getByText("This is a weekly day off.")).toBeVisible();
});

test("marking with the keyboard alone", async ({ page, customer, isMobile }) => {
  test.skip(isMobile, "phones have no Tab key");
  await signIn(page, customer.slug, customer.admin);
  const { section } = await readySchool(page);
  await addStudents(page, section, ["Anu Rao", "Bala Iyer"]);
  await page.goto(`${site(customer.slug)}/attendance/sections/${section.id}/${day(0)}`);
  const first = page.getByRole("group", { name: "Attendance of Anu Rao" }).getByRole("radio", { name: "Present" });
  await expect(first).toBeVisible();
  for (let i = 0; i < 40 && !(await first.evaluate((e) => e === document.activeElement)); i++) await page.keyboard.press("Tab");
  await page.keyboard.press("ArrowRight");
  await chosen(page, "Anu Rao", "Absent");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("status").getByText("Attendance was saved")).toBeVisible();
});
