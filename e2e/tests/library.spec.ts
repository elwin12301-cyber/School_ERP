import type { Page } from "@playwright/test";

import { addStudents, checkScreen, expect, must, openLetter, readySchool, signIn, site, test, writeNotice } from "./support";

const press = (page: Page, name: string | RegExp) =>
  page.getByRole("button", { name, exact: typeof name === "string" }).first().click();
const say = (page: Page, text: string | RegExp) => expect(page.getByText(text).first()).toBeVisible();

/** checkScreen stretches the page, so it is loaded again afterwards. */
async function check(page: Page, name: string) {
  await checkScreen(page, name);
  await page.reload();
}

test("a book is catalogued, lent, reserved by a family and returned", async ({ page, customer }) => {
  test.setTimeout(300_000);
  await signIn(page, customer.slug, customer.admin);
  const ready = await readySchool(page);
  const [anu, bala] = await addStudents(page, ready.section, ["Anu Rao", "Bala Iyer"]);
  await writeNotice(page, ready.school.id);
  const family = await openLetter(page, customer.slug, ready.school.id, anu!.id);
  const at = (path: string) => site(customer.slug) + path;

  await test.step("the library is turned on", async () => {
    await must(page, "POST", `/schools/${ready.school.id}/fee-heads`, { name: "Library", applies_to: "optional" });
    await page.goto(at("/library/setup"));
    await page.getByText("This school uses the library").click();
    await page.getByLabel("Fee type for students' fines").selectOption({ label: "Library" });
    await press(page, "Save");
    await say(page, "Digital items");
    await check(page, "library setup");
  });

  await test.step("a title with one copy and its label", async () => {
    await page.goto(at("/library/catalogue"));
    await press(page, "Add a title");
    await page.getByRole("textbox", { name: "Name", exact: true }).fill("Malgudi Days");
    await page.getByRole("textbox", { name: "Authors" }).fill("R. K. Narayan");
    await page.getByRole("textbox", { name: "Subject" }).fill("Fiction");
    await page.getByRole("textbox", { name: "Language" }).fill("English");
    await press(page, "Save");
    await page.getByRole("textbox", { name: "Copy numbers" }).fill("L1");
    await press(page, "Add copies");
    await say(page, "On the shelf");
    await press(page, "Labels");
    await expect(page.getByRole("img", { name: "L1" })).toBeVisible();
    await checkScreen(page, "a title and its label");
  });

  await test.step("it is lent at the desk", async () => {
    await page.goto(at("/library"));
    await page.getByRole("textbox", { name: "Name or admission number" }).fill("Bala");
    await press(page, "Search");
    await press(page, "Choose Bala Iyer");
    // The return form has a field of the same name, and comes first.
    await page.getByRole("textbox", { name: "Copy number" }).nth(1).fill("L1");
    await press(page, "Lend");
    await say(page, "1 out, limit 2.");
    await check(page, "library desk");
  });

  await test.step("the family of another child reserves it on a phone", async () => {
    await family.setViewportSize({ width: 390, height: 844 });
    await family.goto(at(`/family/${anu!.id}/library`));
    await press(family, "Search");
    await press(family, "Reserve Malgudi Days");
    await say(family, "Waiting for Malgudi Days.");
    await expect(family.getByText("Bala")).toHaveCount(0);
    await check(family, "child library");
  });

  await test.step("on return it is kept for them", async () => {
    await page.goto(at("/library"));
    await page.getByRole("textbox", { name: "Copy number" }).first().fill("L1");
    await press(page, "Return");
    await say(page, /Keep it aside for Anu Rao/);
    await family.goto(at(`/family/${anu!.id}/library`));
    await say(family, /Malgudi Days is ready/);
  });

  await test.step("the stock check and the report", async () => {
    await page.goto(at("/library/stock"));
    await press(page, "Start a stock check");
    await page.getByRole("textbox", { name: "Copy number" }).fill("L1");
    await press(page, "Scan");
    await say(page, "L1: Malgudi Days.");
    await press(page, "Finish the check");
    await say(page, /0 of 1 copies/);
    await check(page, "stock check");
    await page.goto(at("/library/reports"));
    await say(page, "Most borrowed");
    await check(page, "library reports");
  });
});
