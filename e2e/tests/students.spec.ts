import type { Browser, Page } from "@playwright/test";

import { addStaff, call, day, expect, go, mailLink, must, PASSWORD, readySchool, signIn, site, test } from "./support";

const shot = (page: Page, name: string) =>
  process.env.SHOTS ? page.screenshot({ path: `${process.env.SHOTS}/${name}.png`, fullPage: true }) : Promise.resolve();

/** Presses a button of the open dialog and waits until the dialog has closed. */
async function finish(page: Page, button: string) {
  await page.getByRole("dialog").getByRole("button", { name: button, exact: true }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
}

export async function addStudent(page: Page, name: string, extra: object = {}) {
  const [school] = await must(page, "GET", "/schools");
  return must(page, "POST", `/schools/${school.id}/students`, {
    full_name: name, born_on: "2015-06-21", gender: "female", joined_on: day(-50), campus_id: school.campuses[0].id,
    guardians: [{ relationship: "mother", guardian: { full_name: `Parent of ${name}`, phone: "9876543210" } }],
    ...extra,
  });
}

/** A member of staff who has accepted the invitation and signs in on their own device. */
async function activeStaff(page: Page, browser: Browser, slug: string, role: string) {
  const person = await addStaff(page, role, "school");
  const link = await mailLink(person.email, "invitation");
  const own = await (await browser.newContext()).newPage();
  await own.goto(site(slug));
  const token = link.split("token=")[1];
  expect((await call(own, "POST", "/auth/invitations/accept", { token, new_password: PASSWORD })).status).toBeLessThan(300);
  await own.goto(site(slug));
  await expect(own.getByRole("heading", { name: /^Hello/ })).toBeVisible();
  return { ...person, page: own };
}

test("a school adds, places and finds students", async ({ page, browser, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  const { section, year, item, school } = await readySchool(page);
  await must(page, "POST", `/academic-years/${year.id}/sections`, {
    class_id: item.id, campus_id: school.campuses[0].id, sections: [{ name: "B" }],
  });

  await test.step("1. a student with two guardians, then a brother", async () => {
    await go(page, "Students");
    await page.getByRole("link", { name: "Add student" }).click();
    await page.getByLabel("Full name").fill("Kavya Kumar");
    await page.getByLabel("Date of birth").fill("2015-06-21");
    await page.getByLabel("Gender").selectOption("Female");
    await expect(page.getByLabel("Admission number")).toHaveValue("0001");
    await page.getByLabel("Class and section").selectOption("Class 8 A");
    await page.getByLabel("Guardian's name").fill("Meena Kumar");
    await page.getByLabel("Phone").fill("98765 43210");
    await page.getByRole("button", { name: "Add guardian" }).click();
    const second = page.getByRole("group", { name: "Guardian 2" });
    await second.getByLabel("Guardian's name").fill("Ravi Kumar");
    await second.getByLabel("Phone").fill("98765 43211");
    await shot(page, "add");
    await page.getByRole("button", { name: "Save student" }).click();
    await expect(page.getByRole("heading", { name: "Kavya Kumar", level: 1 })).toBeVisible();
    await expect(page.getByText("+919876543211")).toBeVisible();

    await page.getByRole("link", { name: "Back to students" }).click();
    await page.getByRole("link", { name: "Add student" }).click();
    await page.getByLabel("Full name").fill("Arjun Kumar");
    await page.getByLabel("Date of birth").fill("2017-01-05");
    await page.getByLabel("Gender").selectOption("Male");
    await page.getByRole("button", { name: "Guardian of another child" }).click();
    await page.getByLabel("Name or phone").fill("meena");
    await page.getByRole("dialog").getByRole("button", { name: "Search" }).click();
    await page.getByRole("button", { name: "Choose Meena Kumar" }).click();
    await page.getByRole("button", { name: "Save student" }).click();
    await expect(page.getByText("also for 1 other student")).toBeVisible();
  });

  await test.step("1. a duplicate is only a warning, and a new name needs a reason", async () => {
    await page.getByRole("link", { name: "Back to students" }).click();
    await page.getByRole("link", { name: "Add student" }).click();
    await page.getByLabel("Full name").fill("Kavya Kumar");
    await page.getByLabel("Date of birth").fill("2015-06-21");
    await page.getByLabel("Gender").selectOption("Female");
    await page.getByLabel("Guardian's name").fill("Someone Else");
    await page.getByLabel("Phone").fill("9000000009");
    await page.getByRole("button", { name: "Save student" }).click();
    await expect(page.getByText("Check that this is not the same student")).toBeVisible();
    await page.getByRole("button", { name: "Save student" }).click();
    await expect(page.getByRole("heading", { name: "Kavya Kumar", level: 1 })).toBeVisible();
    await page.getByRole("button", { name: "Edit details" }).click();
    await page.getByRole("dialog").getByLabel("Full name").fill("Kavitha Devi");
    await page.getByRole("dialog").getByRole("button", { name: "Save student" }).click();
    await expect(page.getByText("Give a reason to change")).toBeVisible();
    await page.getByRole("dialog").getByLabel("Reason").fill("Wrong name typed");
    await finish(page, "Save student");
    await expect(page.getByRole("heading", { name: "Kavitha Devi", level: 1 })).toBeVisible();
  });

  await test.step("2. places, roll numbers and a move", async () => {
    await page.goto(`${site(customer.slug)}/students/sections/${section.id}`);
    await page.getByRole("button", { name: "Add students to this section" }).click();
    await page.getByRole("dialog").getByText("Arjun Kumar").click();
    await page.getByRole("dialog").getByText("Kavitha Devi").click();
    await finish(page, "Add 2 students");
    await page.getByRole("button", { name: "Give roll numbers" }).click();
    await finish(page, "Give roll numbers");
    await expect(page.getByRole("listitem").filter({ hasText: "Arjun Kumar" })).toContainText("1.");
    await shot(page, "section");
    await page.getByRole("button", { name: "Move Kavitha Devi" }).click();
    await page.getByRole("dialog").getByLabel("Class and section").selectOption({ index: 1 });
    await finish(page, "Move");
    await expect(page.getByText("Kavitha Devi")).toHaveCount(0);
  });

  await test.step("3. search and restricted details", async () => {
    await go(page, "Students");
    await page.getByLabel("Find").fill("43210");
    await page.getByRole("button", { name: "Search" }).click();
    await expect(page.getByRole("row")).toHaveCount(3);
    await shot(page, "search");
    await page.getByRole("link", { name: "Kavya Kumar" }).click();
    await page.getByRole("button", { name: "Open restricted details" }).click();
    await expect(page.getByText("PEN")).toHaveCount(0);
    await page.getByRole("button", { name: "Edit restricted details" }).click();
    await page.getByLabel("Contact limits").fill("Only the parents collect the child");
    await page.getByRole("button", { name: "Save restricted details" }).click();
    await expect(page.getByText("Only the parents collect the child")).toBeVisible();
    await shot(page, "student");
    await page.getByRole("link", { name: "History" }).click();
    await expect(page.getByRole("cell").getByText("Opened restricted details").first()).toBeVisible();
  });

  await test.step("3. a class teacher sees the section and no more", async () => {
    const teacher = await activeStaff(page, browser, customer.slug, "Teacher");
    await must(page, "POST", `/sections/${section.id}/teachers`, { user_id: teacher.id, starts_on: day(-1) });
    await teacher.page.reload();
    await teacher.page.getByRole("link", { name: /Class 8/ }).click();
    await expect(teacher.page.getByRole("link", { name: "Kavya Kumar" })).toBeVisible();
    await expect(teacher.page.getByRole("button", { name: "Give roll numbers" })).toHaveCount(0);
    await teacher.page.getByRole("link", { name: "Kavya Kumar" }).click();
    await expect(teacher.page.getByRole("heading", { name: "Kavya Kumar", level: 1 })).toBeVisible();
    await expect(teacher.page.getByText("21 June")).toBeVisible();
    await expect(teacher.page.getByText("+919876543210")).toBeVisible();
    await expect(teacher.page.getByRole("heading", { name: "Documents" })).toHaveCount(0);
    await expect(teacher.page.getByRole("heading", { name: "Restricted details" })).toHaveCount(0);
    await teacher.page.context().close();
  });

  await test.step("a list is downloaded", async () => {
    await go(page, "Students");
    await page.getByRole("button", { name: "Download list" }).click();
    const saved = page.waitForEvent("download");
    await page.getByRole("dialog").getByRole("button", { name: "Download" }).click();
    expect((await saved).suggestedFilename()).toBe("student-list.xlsx");
  });
});

test("next year, leaving, documents, consents and houses", async ({ page, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  const { school, year, section } = await readySchool(page);
  const first = await addStudent(page, "Anu One", { section_id: section.id });
  await addStudent(page, "Bala Two", { section_id: section.id });
  await addStudent(page, "Chitra Three", { section_id: section.id });
  const url = `/schools/${school.id}`;
  const [nine] = await must(page, "POST", `${url}/classes`, { names: ["Class 9"] });
  const copy = await must(page, "POST", `/academic-years/${year.id}/copy`, {
    name: "Next year", starts_on: day(201), ends_on: day(500), include: ["class_subjects", "sections"],
  });
  await must(page, "POST", `/academic-years/${copy.year.id}/sections`, {
    class_id: nine.id, campus_id: school.campuses[0].id, sections: [{ name: "A" }],
  });

  await test.step("5. promote, repeat and not continue", async () => {
    await page.goto(`${site(customer.slug)}/students/sections/${section.id}`);
    await page.getByRole("link", { name: "Promote to next year" }).click();
    await page.getByLabel("Next year for Bala Two").selectOption("Repeat the class");
    await page.getByLabel("Next year for Chitra Three").selectOption("Decide later");
    await page.getByRole("button", { name: "Check" }).click();
    await expect(page.getByText("Nothing is saved yet.")).toBeVisible();
    await shot(page, "promotion");
    await page.getByRole("button", { name: "Save promotion" }).click();
    await expect(page.getByRole("status").getByText("The promotion was saved")).toBeVisible();
    await page.goto(`${site(customer.slug)}/academics/years/${copy.year.id}`);
    await page.getByRole("button", { name: "Make current" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Make current" }).click();
    await expect(page.getByText("1 student of the present year has no decision")).toBeVisible();
    await page.getByRole("dialog").getByRole("button", { name: "Cancel" }).click();
  });

  await test.step("7. documents and consents", async () => {
    await must(page, "POST", `${url}/consent-purposes`, { name: "Photographs", description: "On the website" });
    await page.goto(`${site(customer.slug)}/students/${first.id}`);
    await page.getByLabel("Name of the document").fill("Birth certificate");
    await page.getByLabel("File", { exact: true }).setInputFiles({
      name: "birth.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4 invented"),
    });
    await page.getByRole("button", { name: "Add document" }).click();
    await expect(page.getByRole("button", { name: "Download Birth certificate" })).toBeVisible();
    await page.getByRole("button", { name: "Record: Photographs" }).click();
    await finish(page, "Save answer");
    await expect(page.getByRole("listitem").filter({ hasText: "Photographs" }).first()).toContainText("Given");
  });

  await test.step("6. leaving, a certificate and readmission", async () => {
    await page.goto(`${site(customer.slug)}/students`);
    await page.getByRole("link", { name: "Chitra Three" }).click();
    await page.getByRole("button", { name: "Record leaving" }).click();
    await page.getByRole("dialog").getByLabel("Last day").fill(day(-1));
    await finish(page, "Record leaving");
    await expect(page.getByText("Former student").first()).toBeVisible();
    await page.getByRole("button", { name: "Transfer certificate", exact: true }).click();
    await page.getByLabel("Certificate number").fill("TC-1");
    await finish(page, "Save certificate");
    await expect(page.getByText("TC-1, issued")).toBeVisible();
    await page.getByRole("button", { name: "Readmit" }).click();
    await finish(page, "Readmit");
    await expect(page.locator(".details").first()).toContainText("Present");
    await expect(page.locator(".details").first()).toContainText("0004");
  });

  await test.step("6. transfer to another school of the organization", async () => {
    await must(page, "POST", "/schools", { name: "Lake School", campus_name: "Lake Campus" });
    const child = await addStudent(page, "Deepa Four");
    await page.goto(`${site(customer.slug)}/students/${child.id}`);
    await page.getByRole("button", { name: "Transfer to another school" }).click();
    await page.getByLabel("Last day at the present school").fill(day(-1));
    await finish(page, "Transfer to another school");
    await expect(page.getByRole("heading", { name: /Lake School/ })).toBeVisible();
    await expect(page.getByText("Joined another school")).toBeVisible();
  });

  await test.step("8. houses", async () => {
    await page.goto(`${site(customer.slug)}/students/settings`);
    for (const name of ["Red", "Blue"]) {
      await page.getByRole("button", { name: "Add house" }).click();
      await page.getByLabel("House name").fill(name);
      await finish(page, "Save house");
    }
    await page.goto(`${site(customer.slug)}/students/sections/${section.id}`);
    await page.getByRole("button", { name: "Share out houses" }).click();
    await finish(page, "Share out houses");
    await expect(page.getByRole("listitem").filter({ hasText: "Anu One" })).toContainText(/Red|Blue/);
  });
});

test("a student is added with the keyboard alone", async ({ page, customer, isMobile }) => {
  test.skip(isMobile, "phones have no Tab key");
  await signIn(page, customer.slug, customer.admin);
  await readySchool(page);
  await page.goto(`${site(customer.slug)}/students/new`);
  await expect(page.getByLabel("Admission number")).toHaveValue("0001");
  const to = async (label: string) => {
    for (let i = 0; i < 40; i++) {
      await page.keyboard.press("Tab");
      const field = page.getByLabel(label, { exact: true }).first();
      if (await field.evaluate((e) => e === document.activeElement).catch(() => false)) return;
    }
    throw new Error(`Tab never reached ${label}`);
  };
  await to("Full name");
  await page.keyboard.type("Keyboard Child");
  await to("Date of birth");
  await page.keyboard.type("21062015");
  await to("Gender");
  await page.keyboard.type("Fem");
  await to("Class and section");
  await page.keyboard.type("Class 8");
  await to("Guardian's name");
  await page.keyboard.type("Meena Kumar");
  await to("Phone");
  await page.keyboard.type("9876543210");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Keyboard Child", level: 1 })).toBeVisible();
});
