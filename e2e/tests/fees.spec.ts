import type { Page } from "@playwright/test";

import { addStudents, chargeClass, day, expect, go, must, readyFees, readySchool, signIn, site, staffPage, test } from "./support";

const shot = (page: Page, name: string) =>
  process.env.SHOTS ? page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage: true }) : Promise.resolve();

async function finish(page: Page, button: string | RegExp) {
  await page.getByRole("dialog").getByRole("button", { name: button }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
}
const press = (page: Page, name: string | RegExp) => page.getByRole("button", { name, exact: typeof name === "string" }).first().click();
const row = (page: Page, text: string | RegExp) => page.getByRole("main").getByRole("listitem").filter({ hasText: text });

test("setting up and charging a class", async ({ page, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  const { section, year, school } = await readySchool(page);
  await must(page, "POST", `/academic-years/${year.id}/copy`, { name: "Next year", starts_on: day(201), ends_on: day(500), include: [] });
  const [anu] = await addStudents(page, section, ["Anu Rao", "Bala Iyer"]);

  await test.step("1. heads, instalments, amounts and a copy", async () => {
    await page.goto(`${site(customer.slug)}/fees/setup`);
    for (const [name, who] of [["Tuition", "Everyone"], ["Transport", "Only chosen students"]] as const) {
      await press(page, "Add kind of fee");
      await page.getByLabel("Name", { exact: true }).fill(name);
      await page.getByLabel("Who pays it?").selectOption(who);
      await finish(page, "Save");
      await expect(row(page, name)).toBeVisible();
    }
    await press(page, "Edit instalments");
    await press(page, "Add instalment");
    const parts = page.getByRole("dialog").getByRole("group");
    for (const [i, due] of [day(-20), day(60)].entries()) {
      await parts.nth(i).getByLabel("Name").fill(`Term ${i + 1}`);
      await parts.nth(i).getByLabel("Due date").fill(due);
    }
    await finish(page, "Save");
    await press(page, "Edit Class 8");
    const heads = page.getByRole("dialog").getByRole("group");
    await heads.filter({ hasText: "Tuition" }).getByLabel("Term 1").fill("12,500.50");
    await heads.filter({ hasText: "Tuition" }).getByLabel("Term 2").fill("12500");
    await heads.filter({ hasText: "Transport" }).getByLabel("Term 1").fill("1000");
    await expect(page.getByText("Total for the year: ₹26,000.50")).toBeVisible();
    await finish(page, "Save");
    await expect(row(page, "Class 8")).toContainText("₹");
    await shot(page, "fee-setup");
    await press(page, "Copy to another year");
    await page.getByLabel("Increase in percent").fill("10");
    await page.getByRole("dialog").getByRole("button", { name: "Check" }).click();
    await expect(page.getByRole("dialog").getByText("Nothing is saved yet.")).toBeVisible();
    await finish(page, "Copy to another year");
  });

  await test.step("2. charge, charge again, then transport for one", async () => {
    await page.goto(`${site(customer.slug)}/fees/charge`);
    await press(page, "Check");
    await expect(page.getByText("₹50,001.00")).toBeVisible();
    await shot(page, "fee-charge");
    await press(page, "Charge now");
    await expect(page.getByText("The class was charged.")).toBeVisible();
    await press(page, "Check");
    await expect(page.getByText("Everyone in this class was already charged.")).toBeVisible();
    await page.goto(`${site(customer.slug)}/fees/students/${anu?.id}`);
    await press(page, "Optional fees");
    await page.getByRole("dialog").getByText("Transport").click();
    await finish(page, "Save optional fees");
    await page.goto(`${site(customer.slug)}/fees/charge`);
    await expect(row(page, "Anu Rao")).toBeVisible();
    await press(page, "Check");
    await press(page, "Charge now");
    await expect(page.getByText("All charges match the plan.")).toBeVisible();
    const account = await must(page, "GET", `/students/${anu?.id}/fees`);
    expect(account.balance).toBe(2_600_050);
  });
  expect(school.id).toBeTruthy();
});

test("collecting, correcting and closing the day", async ({ page, customer }) => {
  test.setTimeout(150_000);
  await signIn(page, customer.slug, customer.admin);
  const ready = await readySchool(page);
  const [anu, bala] = await addStudents(page, ready.section, ["Anu Rao", "Bala Rao"]);
  await readyFees(page, ready);
  await chargeClass(page, ready);
  const settings = `/schools/${ready.school.id}/fee-settings`;
  await must(page, "PATCH", settings, {
    version: 0, receipt_prefix: "R/", cheque_return_charge: 50_000,
    late_rule: { days_of_grace: 10, per: "once", amount: 5_000, maximum: null },
  });
  await must(page, "POST", `/schools/${ready.school.id}/concession-kinds`, { name: "Scholarship" });
  const { page: desk } = await staffPage(page, customer.slug, "Accountant");
  const account = (id = "") => `${site(customer.slug)}/fees/students/${id}`;
  const decide = async (button: string) => {
    await page.goto(`${site(customer.slug)}/fees/requests`);
    await press(page, /^Decide/);
    if (button === "Refuse") await page.getByLabel("Note").fill("Not this time");
    await finish(page, button);
  };

  await test.step("3. the answer is lost, and saving again makes one receipt", async () => {
    await desk.goto(site(customer.slug));
    await go(desk, "Fees");
    await desk.getByLabel("Find").fill("Anu");
    await press(desk, "Search");
    await desk.getByRole("link", { name: "Anu Rao" }).click();
    await shot(desk, "fee-account");
    await press(desk, "Collect fees");
    const dialog = desk.getByRole("dialog");
    await expect(dialog.getByLabel("Amount")).toHaveValue("1050");
    await dialog.getByText("Add the late fee of ₹50.00").click();
    await dialog.getByLabel("Reason for no late fee").fill("First time");
    await dialog.getByLabel("Amount").fill("400");
    await shot(desk, "fee-collect");
    const url = "**/api/v1/fee-payments";
    await desk.route(url, async (route) => {
      const { host } = new URL(route.request().url());
      const answer = await route.fetch({
        url: route.request().url().replace(host, "127.0.0.1:8080"),
        headers: { ...(await route.request().allHeaders()), host },
      });
      expect(answer.status()).toBe(201);
      await route.abort();
    });
    await press(desk, "Collect ₹400.00");
    await expect(dialog.getByRole("alert")).toBeVisible();
    await desk.unroute(url);
    await press(desk, "Collect ₹400.00");
    await expect(desk.getByRole("article")).toContainText("Receipt R/000001");
    await expect(desk.getByRole("article")).toContainText("four hundred", { ignoreCase: true });
    await shot(desk, "fee-receipt");
    await desk.evaluate(() => (window.print = () => undefined));
    await press(desk, "Print");
    await expect(desk.getByText("COPY")).toHaveCount(0);
    await press(desk, "Print");
    await expect(desk.getByText("COPY")).toBeVisible();
    const found = await must(desk, "GET", `/students/${anu?.id}/fees`);
    expect(found.balance).toBe(160_000);
  });

  await test.step("3. brother and sister by cheque, with more than they owe", async () => {
    await desk.goto(account(anu?.id));
    await press(desk, "Collect fees");
    const dialog = desk.getByRole("dialog");
    await press(desk, "Add a brother or sister");
    await dialog.getByLabel("Find").fill("Bala");
    await press(desk, "Search");
    await press(desk, /^Choose Bala Rao/);
    await dialog.getByLabel("Amount for Anu Rao").fill("1800");
    await dialog.getByLabel("Amount for Bala Rao").fill("1050");
    await dialog.getByLabel("Paid by", { exact: true }).selectOption("Cheque or demand draft");
    await dialog.getByLabel("Cheque number").fill("001234");
    await press(desk, "Collect ₹2,850.00");
    await expect(desk.getByRole("article")).toHaveCount(2);
    await shot(desk, "fee-receipts");
  });

  await test.step("4. calls, and nothing for a teacher", async () => {
    await desk.goto(account(anu?.id));
    await press(desk, "Record a call");
    await desk.getByLabel("Promised to pay on").fill(day(5));
    await finish(desk, "Save call");
    await expect(desk.getByText("promised for", { exact: false })).toBeVisible();
    const teacher = await staffPage(page, customer.slug, "Teacher");
    await teacher.page.goto(account(anu?.id));
    await expect(teacher.page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(teacher.page.getByText("₹")).toHaveCount(0);
    await expect(teacher.page.getByRole("link", { name: "Fees", exact: true })).toHaveCount(0);
    await teacher.page.context().close();
  });

  await test.step("5. a concession needs a second person", async () => {
    await desk.goto(account(bala?.id));
    await press(desk, "Ask for a concession");
    await desk.getByLabel("Percent", { exact: true }).fill("50");
    await desk.getByLabel("Reason").fill("Won the competition");
    await finish(desk, "Send request");
    await desk.goto(`${site(customer.slug)}/fees/requests`);
    await expect(desk.getByRole("button", { name: /^Withdraw/ })).toBeVisible();
    await expect(desk.getByRole("button", { name: /^Decide/ })).toHaveCount(0);
    await page.goto(`${site(customer.slug)}/fees/requests`);
    await shot(page, "fee-requests");
    await decide("Approve");
    await expect.poll(async () => (await must(page, "GET", `/students/${bala?.id}/fees`)).balance).toBe(50_000);
  });

  await test.step("6. returned cheque, cancelled receipt", async () => {
    await desk.goto(account(anu?.id));
    await press(desk, "Cheque result");
    await desk.getByLabel("What did the bank do?").selectOption("Returned");
    await finish(desk, "Save result");
    await expect(row(desk, "Returned cheque").first()).toBeVisible();
    await press(desk, "Ask to cancel: Payment ₹400.00");
    await desk.getByLabel("Reason").fill("Wrong student");
    await finish(desk, "Send request");
    await decide("Refuse");
    await desk.reload();
    await expect(desk.getByText("₹2,150.00").first()).toBeVisible();
    await shot(desk, "fee-account-after");
  });

  await test.step("4 and 8. overdue list with download", async () => {
    await desk.goto(`${site(customer.slug)}/fees/overdue`);
    await expect(row(desk, "Anu Rao")).toContainText("+919000000000");
    await shot(desk, "fee-overdue");
    const saved = desk.waitForEvent("download");
    await press(desk, "Download");
    expect((await saved).suggestedFilename()).toBe("overdue-fees.xlsx");
  });

  await test.step("7. close the day and compare the report", async () => {
    await desk.goto(`${site(customer.slug)}/fees/my-day`);
    await desk.getByLabel("Counted cash").fill("300");
    await expect(desk.getByText("Difference: -₹100.00")).toBeVisible();
    await desk.getByLabel("Reason for the difference").fill("Gave wrong change");
    await shot(desk, "fee-day");
    await press(desk, "Close the day");
    await expect(desk.getByText("This day is closed with ₹300.00 in cash.")).toBeVisible();
    await desk.goto(account(anu?.id));
    await press(desk, "Collect fees");
    await press(desk, /^Collect ₹/);
    await expect(desk.getByRole("dialog").getByRole("alert")).toContainText("closed");
    await desk.goto(`${site(customer.slug)}/fees/reports`);
    await expect(desk.getByText("₹3,250.00").first()).toBeVisible();
    await desk.getByLabel("Show by").selectOption("Way of paying");
    await expect(row(desk, "Cheque or demand draft")).toBeVisible();
    await shot(desk, "fee-report");
  });
  await desk.context().close();
});

test("collecting with the keyboard alone", async ({ page, customer, isMobile }) => {
  test.skip(isMobile, "phones have no Tab key");
  await signIn(page, customer.slug, customer.admin);
  const ready = await readySchool(page);
  const [anu] = await addStudents(page, ready.section, ["Anu Rao"]);
  await readyFees(page, ready);
  await chargeClass(page, ready);
  await page.goto(`${site(customer.slug)}/fees/students/${anu?.id}`);
  const tabTo = async (name: string | RegExp, role: "button" | "textbox" = "button") => {
    const target = page.getByRole(role, { name }).first();
    await expect(target).toBeVisible();
    for (let i = 0; i < 60 && !(await target.evaluate((e) => e === document.activeElement)); i++) await page.keyboard.press("Tab");
    await expect(target).toBeFocused();
  };
  await tabTo("Collect fees");
  await page.keyboard.press("Enter");
  await tabTo("Amount", "textbox");
  await page.keyboard.press("Control+A");
  await page.keyboard.type("250.75");
  await tabTo("Collect ₹250.75");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("article")).toContainText("₹250.75");
});
