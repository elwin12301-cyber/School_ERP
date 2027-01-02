import type { Page } from "@playwright/test";

import { checkScreen, day, expect, go, readySchool, signIn, test } from "./support";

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
  await page.getByRole("link", { name: "Admission setup" }).click();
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
  const office = page.url();
  let number = "";
  await test.step("a family applies without an account", async () => {
    await page.goto(new URL("/admissions", office).href);
    await expect(page.getByText("We use these details only to decide on this application.")).toBeVisible();
    await page.getByText("I have read this, and I am the child's parent or legal guardian.").click();
    await page.getByLabel("Child's name").fill("Meera Iyer");
    await page.getByLabel("Date of birth").fill(day(-7 * 365));
    await page.getByLabel("Gender").selectOption("female");
    await page.getByRole("group", { name: "Parent or guardian 1" }).getByLabel("Name").fill("Lakshmi Iyer");
    await page.getByLabel("Phone number").fill("9876543210");
    await shot(page, "apply-form");
    await press(page, "Send application");
    await expect(page.getByRole("heading", { name: "Application sent" })).toBeVisible();
    await shot(page, "apply-sent");
    await press(page, "Continue to add documents");
    await expect(page.getByText("Something is still missing. See below.")).toBeVisible();
    number = (await page.getByRole("heading", { level: 1 }).innerText()).replace("Application ", "");
    await page.getByLabel("File", { exact: true }).setInputFiles({ name: "birth.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4\n%%EOF\n") });
    await press(page, "Add file");
    await expect(page.getByText("The school received your application.")).toBeVisible();
    await shot(page, "apply-mine");
    await press(page, "Leave");
    await expect(page.getByRole("button", { name: "I already applied" })).toBeVisible();
  });
  await test.step("the office checks the application", async () => {
    await page.goto(new URL("/applications", office).href);
    await shot(page, "applications");
    await page.getByRole("link", { name: number }).click();
    await expect(page.getByRole("heading", { name: "Meera Iyer" })).toBeVisible();
    await press(page, "Mark Birth certificate as checked");
    await expect(page.getByText("Checked by the school")).toBeVisible();
    await press(page, "Mark application as checked");
    await expect(page.getByRole("button", { name: "Mark as not checked" })).toBeVisible();
    await shot(page, "application");
  });
  await test.step("a place is offered and the family accepts", async () => {
    await press(page, "Decide");
    await page.getByRole("dialog").getByLabel("Reason").fill("All checks met");
    await finish(page, "Save");
    await expect(page.getByRole("button", { name: "The family accepted" })).toBeVisible();
    await press(page, "Give a new code");
    await page.getByRole("dialog").getByRole("button", { name: "Give a new code" }).click();
    const code = await page.getByRole("dialog").getByRole("status", { name: "Application code" }).innerText();
    await finish(page, "Close");

    await page.goto(new URL("/admissions", office).href);
    await press(page, "I already applied");
    await page.getByLabel("Application number").fill(number);
    await page.getByLabel("Application code").fill(code);
    await press(page, "Open my application");
    await expect(page.getByText("A place is offered to your child.")).toBeVisible();
    await shot(page, "apply-offer");
    await press(page, "Accept the place");
    await finish(page, "Accept the place");
    await expect(page.getByText("You accepted the place.")).toBeVisible();

    await page.goto(new URL("/applications", office).href);
    await page.getByRole("link", { name: "Places and waiting lists" }).click();
    await page.getByRole("link", { name: "Class 8" }).click();
    await expect(page.getByRole("heading", { name: "Waiting list" })).toBeVisible();
    await expect(page.getByRole("link", { name: number })).toBeVisible();
    await expect(page.getByText("The waiting list is empty.")).toBeVisible();
    await shot(page, "class-places");
  });
  await test.step("the office takes the admission fee", async () => {
    await page.goto(new URL("/applicant-fees", office).href);
    await press(page, "Fees and receipts of Meera Iyer");
    await shot(page, "fees-take");
    await page.getByRole("dialog").getByRole("button", { name: "Take ₹1,500.00" }).click();
    await expect(page.getByRole("dialog").getByRole("heading", { name: /^Receipt / })).toBeVisible();
    await shot(page, "fees-receipt");
    await page.getByRole("dialog").getByRole("button", { name: "Close" }).last().click();
    await page.getByRole("dialog").getByRole("button", { name: "Give money back" }).click();
    await page.getByRole("dialog").getByLabel("Reason").fill("Paid by mistake");
    await shot(page, "fees-give-back");
    await press(page, "Cancel");
    await finish(page, "Close");
    await shot(page, "fees");
  });
  await test.step("the child is admitted", async () => {
    await page.goto(new URL("/applications", office).href);
    await page.getByRole("link", { name: number }).click();
    await press(page, "Admit");
    await expect(page.getByRole("dialog").getByLabel("Joining date")).toBeVisible();
    await shot(page, "admit");
    await finish(page, "Admit");
    await page.getByRole("link", { name: "Open the student record" }).click();
    await expect(page.getByRole("heading", { name: "Meera Iyer" })).toBeVisible();
  });
});

test("a test for a higher class", async ({ page, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  await readySchool(page);
  await go(page, "Admissions");
  await page.getByRole("link", { name: "Admission setup" }).click();
  await page.getByText("Use admissions for this school").click();
  await press(page, "Save");
  await press(page, "Add a round");
  await page.getByLabel("Name").fill("Admissions 2027");
  await page.getByLabel("First day for applications").fill(day(-1));
  await page.getByLabel("Last day for applications").fill(day(30));
  await finish(page, "Save");
  await press(page, "Add a class to Admissions 2027");
  // Saving before the list of classes has arrived sends no class.
  await expect(page.getByRole("dialog").getByLabel("Class", { exact: true })).toContainText("Class 8");
  await page.getByLabel("Seats").fill("10");
  await page.getByLabel("Is this one of classes 1 to 8?").selectOption("no");
  await page.getByText("Hold a test or interview").click();
  await shot(page, "steps-setup");
  await finish(page, "Save");
  await press(page, "Write the notice");
  await page.getByLabel("Text of the notice").fill("We use these details only to decide on this application.");
  await finish(page, "Save");
  await press(page, "Open round");
  await finish(page, "Open round");
  const office = page.url();

  await page.goto(new URL("/admissions", office).href);
  await page.getByText("I have read this, and I am the child's parent or legal guardian.").click();
  await page.getByLabel("Child's name").fill("Ravi Kumar");
  await page.getByLabel("Date of birth").fill(day(-14 * 365));
  await page.getByLabel("Gender").selectOption("male");
  await page.getByRole("group", { name: "Parent or guardian 1" }).getByLabel("Name").fill("Sunil Kumar");
  await page.getByLabel("Phone number").fill("9876543211");
  await press(page, "Send application");
  const number = await page.getByRole("status", { name: "Application number" }).innerText();
  const code = await page.getByRole("status", { name: "Application code" }).innerText();

  await page.goto(new URL("/applications", office).href);
  await page.getByRole("link", { name: "Places and waiting lists" }).click();
  await page.getByRole("link", { name: "Class 8" }).click();
  await press(page, "Plan a test or interview");
  await page.getByLabel("Date").fill(day(0));
  await page.getByLabel("Starts at").fill("10:00");
  await page.getByLabel("Place", { exact: true }).fill("Main hall");
  await page.getByLabel("What to bring").fill("A blue pen");
  await page.getByLabel("Places", { exact: true }).fill("20");
  await finish(page, "Save");
  await page.getByRole("button", { name: /^Give this time:/ }).click();
  await page.getByText(`Ravi Kumar, ${number}`).click();
  await finish(page, "Save");
  await expect(page.getByText("1 of 20 places given")).toBeVisible();
  await page.getByRole("button", { name: /^Results:/ }).click();
  await page.getByLabel("Marks").fill("45.5");
  await press(page, "Save the result of Ravi Kumar");
  await expect(page.getByRole("dialog").getByLabel("Reason")).toBeVisible();
  await shot(page, "steps-results");
  await finish(page, "Close");
  await expect(page.getByRole("cell", { name: "45.5" })).toBeVisible();
  await shot(page, "steps-class");

  await page.goto(new URL("/admissions", office).href);
  await press(page, "I already applied");
  await page.getByLabel("Application number").fill(number);
  await page.getByLabel("Application code").fill(code);
  await press(page, "Open my application");
  await expect(page.getByText("Bring: A blue pen")).toBeVisible();
  await expect(page.getByText("45.5")).toHaveCount(0);
  await shot(page, "steps-family");
});

test("an enquiry becomes an application", async ({ page, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  await readySchool(page);
  await go(page, "Admissions");
  await page.getByRole("link", { name: "Admission setup" }).click();
  await page.getByText("Use admissions for this school").click();
  await page.getByText("Let families send a short enquiry from the admission page").click();
  await press(page, "Save");
  await press(page, "Add a round");
  await page.getByLabel("Name").fill("Admissions 2027");
  await page.getByLabel("First day for applications").fill(day(-1));
  await page.getByLabel("Last day for applications").fill(day(30));
  await finish(page, "Save");
  await press(page, "Add a class to Admissions 2027");
  await page.getByLabel("Seats").fill("10");
  await page.getByLabel("Is this one of classes 1 to 8?").selectOption("yes");
  await finish(page, "Save");
  await press(page, "Write the notice");
  await page.getByLabel("Text of the notice").fill("We use these details only to call you back.");
  await finish(page, "Save");
  await press(page, "Open round");
  await finish(page, "Open round");
  const office = page.url();

  await page.goto(new URL("/admissions", office).href);
  await press(page, "Just ask a question");
  const form = page.getByRole("form", { name: "Ask the school to call you" });
  await form.getByLabel("Your name or the parent's name").fill("Lata Das");
  await form.getByLabel("Phone number").fill("9876500011");
  await form.getByLabel("Child's name").fill("Mina Das");
  await shot(page, "enquiry-public");
  await press(page, "Ask for a call");
  await expect(page.getByText("Thank you. The school will call you.")).toBeVisible();

  await page.goto(new URL("/applications", office).href);
  await page.getByRole("link", { name: "Enquiries" }).click();
  await expect(page.getByText("Lata Das")).toBeVisible();
  await shot(page, "enquiries");
  await page.getByRole("link", { name: "Enter application" }).click();
  await expect(page.getByLabel("Child's name")).toHaveValue("Mina Das");
  await page.getByLabel("Date of birth").fill(day(-7 * 365));
  await page.getByLabel("Gender").selectOption("female");
  await press(page, "Save");
  await expect(page.getByRole("heading", { name: "Mina Das" })).toBeVisible();
  const application = page.url();

  await test.step("the overview matches the list, and the list can be downloaded", async () => {
    await page.goto(new URL("/applications", office).href);
    await page.getByRole("link", { name: "Admission figures" }).click();
    const byClass = page.getByRole("table", { name: "Seats and applications by class" });
    await expect(byClass).toBeVisible();
    await shot(page, "admission-overview");
    const downloaded = page.waitForEvent("download");
    await press(page, "Download the list");
    expect((await downloaded).suggestedFilename()).toBe("applications.xlsx");
    await byClass.getByRole("row").nth(1).getByRole("link").first().click();
    await expect(page.getByRole("row", { name: /Mina Das/ })).toBeVisible();
  });
  await test.step("every screen passes the accessibility checks", async () => {
    const screens = ["", "/overview", "/enquiries", "/places", "/setup", "/new"].map((s) => `/applications${s}`);
    for (const path of [...screens, application, "/applicant-fees", "/admissions"]) {
      await page.goto(new URL(path, office).href);
      await checkScreen(page, path);
    }
  });
});
