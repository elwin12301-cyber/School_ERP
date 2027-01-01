import type { Page } from "@playwright/test";

import { addStudents, chargeClass, expect, must, openLetter, readyFees, readyPayments, readySchool, settle, signIn, site, staffPage, test, writeNotice } from "./support";

const shot = (page: Page, name: string) =>
  process.env.SHOTS ? page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage: true }) : Promise.resolve();
const press = (page: Page, name: string | RegExp) => page.getByRole("button", { name, exact: typeof name === "string" }).first().click();
async function finish(page: Page, button: string) {
  await page.getByRole("dialog").getByRole("button", { name: button }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
}

test("a family pays online, and the school returns a part", async ({ page, customer }) => {
  test.setTimeout(240_000);
  const at = (path: string) => site(customer.slug) + path;
  await signIn(page, customer.slug, customer.admin);
  const ready = await readySchool(page);
  const [anu] = await addStudents(page, ready.section, ["Anu Rao"]);
  await readyFees(page, ready);
  await chargeClass(page, ready);
  await writeNotice(page, ready.school.id);
  const family = await openLetter(page, customer.slug, ready.school.id, anu!.id);
  const { page: desk } = await staffPage(page, customer.slug, "Accountant");
  const { dues } = await must(page, "GET", `/students/${anu!.id}/fees`);
  const charges = dues.map((d: { charge_id: string }) => d.charge_id);
  const key = `inv_test_${customer.slug}`;
  const pay = `/family/pay/${anu!.id}`;

  await test.step("the school connects its account", async () => {
    await page.goto(at("/fees"));
    await page.getByRole("link", { name: "Online payments" }).click();
    await page.getByRole("link", { name: "Online payment setup" }).click();
    await page.getByLabel("Provider", { exact: true }).selectOption("Invented provider, for tests only");
    await page.getByLabel("Key ID").fill(key);
    await page.getByLabel("Key secret").fill("wrong");
    await page.getByLabel("Webhook secret").fill("a-long-secret-for-messages");
    await shot(page, "pay-setup-empty");
    await press(page, "Check and connect");
    await expect(page.getByRole("alert")).toBeVisible();
    await page.getByLabel("Key secret").fill("right-secret");
    await page.getByLabel("Webhook secret").fill("a-long-secret-for-messages");
    await press(page, "Check and connect");
    await expect(page.getByText("This is a test account. No real money moves.")).toBeVisible();
    await page.getByText(/^Families can pay online(?! now)/).first().click();
    await page.getByText("Families may pay a part of the dues").click();
    await page.getByLabel("Lowest amount of a part payment").fill("100");
    await press(page, "Save");
    await expect(page.getByText("Families can pay online now.")).toBeVisible();
    await shot(page, "pay-setup");
  });

  await test.step("cancelling and failing change nothing", async () => {
    await family.goto(at(`/family/${anu!.id}/fees`));
    await family.getByRole("link", { name: /^Pay/ }).first().click();
    await expect(family.getByText("Hill School").last()).toBeVisible();
    await shot(family, "pay-choose");
    await press(family, "Pay ₹1,000.00");
    await expect(family.getByText("asks for ₹1,000.00")).toBeVisible();
    await press(family, "Cancel");
    await expect(family.getByText("The payment of ₹1,000.00 is not finished yet.")).toBeVisible();
    await shot(family, "pay-not-finished");
    await press(family, "Go on to pay");
    await press(family, "Let the payment fail");
    await expect(family.getByText("The payment of ₹1,000.00 did not go through.")).toBeVisible();
    await shot(family, "pay-failed");
  });

  await test.step("a payment without an answer is not asked for twice", async () => {
    await family.getByRole("link", { name: "Try again" }).click();
    await press(family, "Pay ₹1,000.00");
    await press(family, "Give no answer yet");
    await expect(family.getByText("Your payment of ₹1,000.00 is being checked.")).toBeVisible();
    await shot(family, "pay-checking");
    await family.goto(at(pay));
    await press(family, "Pay ₹1,000.00");
    await expect(family.getByRole("button", { name: "Pay all the same" })).toBeVisible();
    await shot(family, "pay-running");
  });

  await test.step("a payment goes through, with a receipt", async () => {
    await press(family, "Pay all the same");
    await press(family, "Pay");
    await expect(family.getByText("₹1,000.00 was paid. Thank you.")).toBeVisible();
    await shot(family, "pay-paid");
    await family.getByRole("link", { name: "Show receipt" }).click();
    await expect(family.getByRole("article")).toContainText("₹1,000.00");
    await shot(family, "pay-receipt");
  });

  await test.step("the school sees payments, transfers and differences", async () => {
    settle(key);
    await expect.poll(async () => (await must(desk, "GET", `/schools/${ready.school.id}/settlements`)).items.length, { timeout: 30_000 }).toBe(1);
    await desk.goto(at("/fees/online"));
    await expect(desk.getByRole("row", { name: /Anu Rao.*₹1,000.00.*Paid/ })).toBeVisible();
    await shot(desk, "pay-list");
    await press(desk, /^Close: Not from this system/);
    await desk.getByLabel("Note", { exact: true }).fill("Payment for the school shop");
    await finish(desk, "Close");
    await expect(desk.getByText("Everything fits.")).toBeVisible();
    await desk.getByRole("link", { name: "Transfers to the bank" }).click();
    await shot(desk, "pay-transfers");
    await desk.getByRole("table").getByRole("link").first().click();
    await expect(desk.getByText("Not in the accounts")).toBeVisible();
    await shot(desk, "pay-transfer");
  });

  await test.step("a refund needs a second person and goes back by the provider", async () => {
    const kind = await must(page, "POST", `/schools/${ready.school.id}/concession-kinds`, { name: "Scholarship" });
    const asked = await must(desk, "POST", `/students/${anu!.id}/fee-requests`, {
      kind: "concession", concession_kind_id: kind.id, percent: 75, later_charges: false, charge_ids: charges, reason: "Scholarship",
    }, { "Idempotency-Key": crypto.randomUUID() });
    await must(page, "POST", `/fee-requests/${asked.id}/decision`, { version: asked.version, approve: true, note: "Agreed" });
    await desk.goto(at(`/fees/students/${anu!.id}`));
    await press(desk, "Ask for a refund of the online payment of ₹1,000.00");
    await desk.getByRole("dialog").getByLabel("Amount").fill("300");
    await desk.getByLabel("Reason").fill("Scholarship was given later");
    await shot(desk, "pay-ask-refund");
    await finish(desk, "Send request");
    await page.goto(at("/fees/requests"));
    await press(page, /^Decide/);
    await shot(page, "pay-decide-refund");
    await finish(page, "Approve");
    await expect(async () => {
      await desk.goto(at("/fees/online"));
      await expect(desk.getByText("₹300.00 returned")).toBeVisible({ timeout: 2_000 });
    }).toPass({ timeout: 30_000 });
    await desk.goto(at(`/fees/students/${anu!.id}`));
    await shot(desk, "pay-account");
  });
});

test("paying with the keyboard alone", async ({ page, customer, isMobile }) => {
  test.skip(isMobile, "phones have no Tab key");
  await signIn(page, customer.slug, customer.admin);
  const ready = await readySchool(page);
  const [anu] = await addStudents(page, ready.section, ["Anu Rao"]);
  await readyFees(page, ready);
  await chargeClass(page, ready);
  await writeNotice(page, ready.school.id);
  await readyPayments(page, ready.school.id, customer.slug);
  const family = await openLetter(page, customer.slug, ready.school.id, anu!.id);
  const tabTo = async (role: "button" | "link" | "checkbox" | "textbox", name: string | RegExp) => {
    const target = family.getByRole(role, { name, exact: typeof name === "string" }).first();
    await expect(target).toBeVisible();
    for (let i = 0; i < 60 && !(await target.evaluate((e) => e === document.activeElement)); i++) await family.keyboard.press("Tab");
    await expect(target).toBeFocused();
  };
  const press = async (role: "button" | "link", name: string | RegExp) => {
    await tabTo(role, name);
    await family.keyboard.press("Enter");
  };
  await family.goto(`${site(customer.slug)}/family/${anu!.id}/fees`);
  await press("link", /^Pay/);
  await tabTo("checkbox", "Pay only a part now");
  await family.keyboard.press("Space");
  await tabTo("textbox", /^Amount/);
  await family.keyboard.press("Control+a");
  await family.keyboard.type("250");
  await press("button", "Pay ₹250.00");
  await expect(family.getByText("asks for ₹250.00")).toBeVisible();
  await press("button", "Pay");
  await expect(family.getByText("₹250.00 was paid. Thank you.")).toBeVisible();
  await press("link", "Show receipt");
  await expect(family.getByRole("article")).toContainText("₹250.00");
});
