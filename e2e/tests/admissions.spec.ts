import type { Page } from "@playwright/test";

import { day, expect, go, readySchool, signIn, test } from "./support";

const shot = (page: Page, name: string) =>
  process.env.SHOTS ? page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage: true }) : Promise.resolve();

async function finish(page: Page, button: string) {
  await page.getByRole("dialog").getByRole("button", { name: button }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
}
const press = (page: Page, name: string) => page.getByRole("button", { name, exact: true }).first().click();

test("turning admissions on and opening a round", async ({ page, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  await readySchool(page);
  await go(page, "Admissions");
  await test.step("admissions is off at first", async () => {
    await page.getByText("Use admissions for this school").click();
    await press(page, "Save");
    await expect(page.getByRole("heading", { name: "Admission rounds" })).toBeVisible();
  });
  await test.step("a round with a class", async () => {
    await press(page, "Add a round");
    await page.getByLabel("Name").fill("Admissions 2027");
    await page.getByLabel("First day for applications").fill(day(-1));
    await page.getByLabel("Last day for applications").fill(day(30));
    await finish(page, "Save");
    await press(page, "Add a class to Admissions 2027");
    await page.getByLabel("Seats").fill("30");
    await page.getByLabel("Is this one of classes 1 to 8?").selectOption("yes");
    await page.getByRole("group", { name: "Lowest age" }).getByLabel("Years").fill("6");
    await page.getByLabel("Age is counted on").fill(day(90));
    await page.getByText("Birth certificate").click();
    await page.getByLabel("Admission fee").fill("1500");
    await finish(page, "Save");
    await expect(page.getByText("30 seats, admission fee ₹1,500.00, 1 document asked, no test or interview")).toBeVisible();
  });
  await test.step("it opens only with a privacy notice", async () => {
    await press(page, "Open round");
    await page.getByRole("dialog").getByRole("button", { name: "Open round" }).click();
    await expect(page.getByRole("dialog").getByText("Write the privacy notice for admissions first.")).toBeVisible();
    await page.getByRole("dialog").getByRole("button", { name: "Cancel" }).click();
    await press(page, "Write the notice");
    await page.getByLabel("Text of the notice").fill("We use these details only to decide on this application.");
    await finish(page, "Save");
    await press(page, "Open round");
    await finish(page, "Open round");
    await expect(page.getByRole("button", { name: "Close round" })).toBeVisible();
    await shot(page, "admission-setup");
  });
});
