import type { Page } from "@playwright/test";

import { addStudents, checkScreen, day, expect, go, must, openLetter, readySchool, signIn, site, staffPage, test, writeNotice } from "./support";

const press = (page: Page, name: string | RegExp) =>
  page.getByRole("button", { name, exact: typeof name === "string" }).first().click();
const say = (page: Page, text: string) => expect(page.getByText(text).first()).toBeVisible();

/** checkScreen stretches the page, so it is loaded again afterwards. */
async function check(page: Page, name: string) {
  await checkScreen(page, name);
  await page.reload();
}

test("a circular, a school notice with approval, and a conversation", async ({ page, customer }) => {
  test.setTimeout(300_000);
  await signIn(page, customer.slug, customer.admin);
  const ready = await readySchool(page);
  const [anu] = await addStudents(page, ready.section, ["Anu Rao", "Bala Iyer"]);
  await writeNotice(page, ready.school.id);
  const family = await openLetter(page, customer.slug, ready.school.id, anu!.id);
  const teacher = await staffPage(page, customer.slug, "Teacher");
  await must(page, "POST", `/sections/${ready.section.id}/teachers`, { user_id: teacher.id, starts_on: day(-10) });
  const { page: principal } = await staffPage(page, customer.slug, "Principal");
  const at = (path: string) => site(customer.slug) + path;

  await test.step("the feature is turned on", async () => {
    await page.goto(at("/circulars/setup"));
    await page.getByText("Turn communication on for this school").click();
    await press(page, "Save");
    await say(page, "Automatic notices");
    await check(page, "communication settings");
  });

  await test.step("a teacher writes to their own section, and it goes at once", async () => {
    await teacher.page.goto(at("/"));
    await go(teacher.page, "Circulars");
    await press(teacher.page, "Write a circular");
    const dialog = teacher.page.getByRole("dialog");
    await dialog.getByText(/Class 8/).click();
    await dialog.getByLabel("Title").fill("Bring a water bottle");
    await dialog.getByLabel("Text").fill("The days are hot. Please send water with your child.");
    await checkScreen(teacher.page, "write a circular");
    await teacher.page.reload();
    await press(teacher.page, "Write a circular");
    await dialog.getByText(/Class 8/).click();
    await dialog.getByLabel("Title").fill("Bring a water bottle");
    await dialog.getByLabel("Text").fill("The days are hot. Please send water with your child.");
    await say(teacher.page, "people will be told");
    await dialog.getByRole("button", { name: "Save draft" }).click();
    await press(teacher.page, "Send");
    await expect(teacher.page.getByRole("table", { name: "Who was told" })).toBeVisible();
    await check(teacher.page, "circulars");
  });

  await test.step("a notice to the whole school waits for a second person", async () => {
    await page.goto(at("/circulars"));
    await press(page, "Write a circular");
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Send to").selectOption("school");
    await dialog.getByLabel("Title").fill("Annual day");
    await dialog.getByLabel("Text").fill("Annual day is on Friday. Will you come?");
    await dialog.getByText("Ask for a yes or no answer").click();
    await dialog.getByRole("button", { name: "Save draft" }).click();
    await press(page, "Ask for approval");
    await say(page, "Waiting for approval");

    await principal.goto(at("/circulars"));
    await press(principal, "Open Annual day");
    await press(principal, "Approve and send");
    await say(principal, "Approved and sent.");
  });

  await test.step("the family reads and answers", async () => {
    await family.goto(at("/"));
    await go(family, "School news");
    // Sending goes on for a moment after the approval.
    await expect(async () => {
      await family.reload();
      await expect(family.getByRole("heading", { name: "Annual day" })).toBeVisible({ timeout: 2000 });
    }).toPass({ timeout: 30_000 });
    await say(family, "Bring a water bottle");
    await press(family, "Yes to Annual day");
    await say(family, "Saved.");
    await check(family, "school news");
  });

  await test.step("the guardian and the class teacher write to each other", async () => {
    await family.goto(at(`/family/${anu!.id}/messages`));
    await family.getByRole("textbox", { name: "Message" }).fill("Anu will be late on Monday.");
    await press(family, "Send");
    await say(family, "Anu will be late on Monday.");
    await check(family, "family messages");

    await teacher.page.goto(at("/messages"));
    await press(teacher.page, /^Open the conversation with Parent 0/);
    await say(teacher.page, "Anu will be late on Monday.");
    await teacher.page.getByRole("textbox", { name: "Your reply" }).fill("Thank you for telling me.");
    await press(teacher.page, "Send");
    await say(teacher.page, "Thank you for telling me.");
    await check(teacher.page, "teacher messages");

    await principal.goto(at("/messages"));
    await press(principal, /^Open the conversation with/);
    await principal.getByRole("textbox", { name: "Reason" }).fill("A complaint was made");
    await press(principal, "Open");
    await say(principal, "Anu will be late on Monday.");
    await checkScreen(principal, "oversight");
  });
});
