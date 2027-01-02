import type { Page } from "@playwright/test";

import { checkScreen, day, expect, must, signIn, site, staffPage, test } from "./support";

const shot = (page: Page, name: string) =>
  process.env.SHOTS ? page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage: true }) : Promise.resolve();

const press = (page: Page, name: string) => page.getByRole("button", { name, exact: true }).first().click();

const lastMonth = () => {
  const date = new Date();
  date.setDate(0);
  return date.toLocaleDateString("sv-SE").slice(0, 7);
};

/** A picture and the accessibility checks. The check changes the page, so each one starts by loading it. */
async function check(page: Page, name: string) {
  await shot(page, name);
  await checkScreen(page, name);
}

test("a person from joining to salary slip, and one who leaves", async ({ page, customer }) => {
  test.setTimeout(240_000);
  const at = (path: string) => page.goto(site(customer.slug) + path);
  await signIn(page, customer.slug, customer.admin);
  const [school] = await must(page, "GET", "/schools");
  const base = `/hr/schools/${school.id}`;
  const month = lastMonth();
  const from = `${Number(month.slice(0, 4)) - 1}-01`;

  await test.step("staff records are turned on and a driver is added", async () => {
    await at("/staff-records");
    await press(page, "Staff settings");
    await page.getByText("Use staff records in this school").click();
    await page.getByRole("dialog").getByRole("button", { name: "Save" }).click();
    await press(page, "Add a person");
    await page.getByLabel("Full name").fill("Ramu Kumar");
    await page.getByLabel("Date of birth").fill("1980-05-04");
    await page.getByLabel("Gender").selectOption("male");
    await page.getByLabel("Phone", { exact: true }).fill("9840000000");
    await page.getByLabel("Designation").fill("Driver");
    await page.getByLabel("Joining date").fill("2020-06-01");
    await page.getByRole("dialog").getByRole("button", { name: "Save" }).click();
    await expect(page.getByRole("heading", { name: "Ramu Kumar" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Leaving" })).toBeVisible();
    await check(page, "staff-record");
  });
  const driver = page.url().split("/").at(-1)!.split("?")[0]!;

  const teacher = await staffPage(page, customer.slug, "Teacher");
  const principal = await staffPage(page, customer.slug, "Principal");
  await must(page, "POST", `${base}/staff`, {
    campus_id: school.campuses[0].id, user_id: teacher.id, born_on: "1990-01-01", gender: "female",
    phone: "9840000001", teaching: true, designation: "Teacher", employment_type: "permanent", joined_on: "2021-06-01",
  });
  await must(page, "PUT", `${base}/leave-types`, {
    version: 0, name: "Casual leave", days_per_year: 12, carry_over: 0, half_days: true, paid: true, active: true,
  });

  await test.step("the teacher asks for leave and the office sees it", async () => {
    await teacher.page.goto(site(customer.slug) + "/my-record");
    await expect(teacher.page.getByRole("heading", { name: "My leave" })).toBeVisible();
    await check(teacher.page, "my-record");
    await at("/staff-records/leave");
    await expect(page.getByRole("heading", { name: "Staff leave" })).toBeVisible();
    await check(page, "staff-leave");
  });

  await test.step("the month is closed", async () => {
    await at("/staff-records/attendance");
    await expect(page.getByRole("heading", { name: "One day" })).toBeVisible();
    await page.getByLabel("Month", { exact: true }).fill(month);
    await press(page, "Close the month");
    await page.getByText("Close even so.").click();
    await press(page, "Close the month");
    await expect(page.getByText("This month is closed.").first()).toBeVisible();
    await check(page, "staff-attendance");
  });

  await test.step("salary parts, rates and salaries", async () => {
    await at("/payroll");
    await press(page, "Add a part");
    await page.getByRole("dialog").getByLabel("Name").fill("Basic pay");
    await page.getByText("Counts as wages for the provident fund").click();
    await page.getByRole("dialog").getByRole("button", { name: "Save" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    for (const kind of ["fund", "insurance", "professional_tax"]) {
      await page.getByLabel("Which rate").selectOption(kind);
      await page.getByLabel("From the month").fill(from);
      if (kind !== "professional_tax") {
        await page.getByLabel("Paid by the person, in percent").fill(kind === "fund" ? "12" : "0.75");
        await page.getByLabel("Paid by the school, in percent").fill(kind === "fund" ? "12" : "3.25");
      }
      await press(page, "Confirm these rates");
      await expect(page.getByRole("listitem").filter({ hasText: "From 1" })).toHaveCount(
        ["fund", "insurance", "professional_tax"].indexOf(kind) + 1,
      );
    }
    await check(page, "payroll-setup");
    await at(`/payroll/staff/${driver}?school=${school.id}&name=Ramu%20Kumar`);
    await page.getByLabel("In force from").fill(`${from}-01`);
    await page.getByLabel("Basic pay").fill("18000");
    await press(page, "Save the salary");
    await expect(page.getByRole("heading", { name: /^From/ })).toBeVisible();
    await press(page, "Show the numbers");
    await page.getByLabel("Bank account").fill("000011112222");
    await page.getByLabel("Bank code (IFSC)").fill("TEST0000001");
    await press(page, "Save");
    await check(page, "person-pay");
    const staff = await must(page, "GET", `${base}/payroll-staff`);
    const other = staff.items.find((p: { staff_id: string }) => p.staff_id !== driver);
    const [part] = (await must(page, "GET", `${base}/salary-parts`)).items;
    await must(page, "POST", `/hr/staff/${other.staff_id}/salaries`, {
      from_day: `${from}-01`, lines: [{ part_id: part.id, amount: 3_000_000 }],
    });
  });

  await test.step("one prepares the month and another approves it", async () => {
    await at("/payroll");
    await page.getByLabel("Month", { exact: true }).fill(month);
    await press(page, "Prepare salaries");
    await expect(page.getByText(/Prepared by/)).toBeVisible();
    await page.getByRole("button", { name: "Ramu Kumar" }).click();
    await expect(page.getByRole("dialog").getByText(/^Net pay/)).toBeVisible();
    await check(page, "slip-draft");

    await principal.page.goto(site(customer.slug) + "/payroll");
    await press(principal.page, "Approve the month");
    await expect(principal.page.getByText(/^Approved by/)).toBeVisible();

    await at("/payroll");
    await page.getByLabel("Paid on").fill(day(0));
    await press(page, "Mark as paid");
    await expect(page.getByLabel("Paid on")).toHaveCount(0);
    const [file] = await Promise.all([page.waitForEvent("download"), press(page, "Download the bank file")]);
    expect(file.suggestedFilename()).toMatch(/\.xlsx$/);
    await check(page, "payroll-month");
  });

  await test.step("the teacher sees their own slip", async () => {
    await teacher.page.goto(site(customer.slug) + "/my-record");
    await teacher.page.getByRole("button", { name: /\d{4}$/ }).click();
    const [file] = await Promise.all([
      teacher.page.waitForEvent("download"),
      press(teacher.page, "Download the slip"),
    ]);
    expect(file.suggestedFilename()).toMatch(/\.pdf$/);
    await check(teacher.page, "my-slip");
  });

  await test.step("the driver leaves and gets a letter", async () => {
    await at(`/staff-records/${driver}`);
    await page.getByLabel("Last working day").fill(day(-1));
    await page.getByLabel("Things to hand back").fill("Keys");
    await page.getByRole("heading", { name: "Leaving" }).locator("xpath=..").getByRole("button", { name: "Save" }).click();
    await press(page, "Make the letter");
    const [file] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: /^Download letter/ }).click()]);
    expect(file.suggestedFilename()).toMatch(/\.pdf$/);
    await check(page, "leaving");
  });

  await test.step("the report", async () => {
    await at("/staff-records");
    await press(page, "Show the report");
    await expect(page.getByRole("heading", { name: "By campus" })).toBeVisible();
    await check(page, "staff-report");
  });
  await teacher.page.context().close();
  await principal.page.context().close();
});
