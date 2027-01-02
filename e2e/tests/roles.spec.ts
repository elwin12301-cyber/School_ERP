import { addCustomer, addStaff, call, expect, go, mailLink, mfaCode, PASSWORD, signIn, site, test } from "./support";

test("a school administrator works only within their school", async ({ page, browser, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  await go(page, "Schools");
  await page.getByRole("button", { name: "Add school" }).click();
  await page.getByLabel("School name").fill("Lake School");
  await page.getByLabel("First campus").fill("North Campus");
  await page.getByRole("dialog").getByRole("button", { name: "Add school" }).click();
  await expect(page.getByRole("heading", { name: "Lake School" })).toBeVisible();
  const staff = await addStaff(page, "School administrator");
  const teacher = await addStaff(page, "Teacher");

  const theirs = await (await browser.newContext()).newPage();
  await theirs.goto(await mailLink(staff.email, "invitation"));
  await theirs.getByLabel("New password").fill(PASSWORD);
  await theirs.getByRole("button", { name: "Set password and continue" }).click();
  await theirs.getByRole("button", { name: "Set up two-step verification" }).click();
  const secret = await theirs.getByLabel("Authenticator key").innerText();
  await theirs.getByLabel("6-digit code from the app").fill(mfaCode(secret));
  await theirs.getByRole("button", { name: "Turn on" }).click();
  await theirs.getByRole("button", { name: "I have saved them" }).click();

  await go(theirs, "Staff");
  await theirs.getByRole("link", { name: teacher.full_name }).click();
  await theirs.getByRole("button", { name: "Give role" }).click();
  const dialog = theirs.getByRole("dialog");
  const roles = await dialog.getByLabel("Role", { exact: true }).locator("option").allInnerTexts();
  expect(roles).not.toContain("Organization administrator");
  const places = await dialog.getByLabel("Where the role applies").locator("option").allInnerTexts();
  expect(places.join()).not.toMatch(/Lake School|Whole organization/);
  await dialog.getByLabel("Role", { exact: true }).selectOption({ label: "Librarian" });
  await dialog.getByLabel("Where the role applies").selectOption({ label: "Hill School, all campuses" });
  await dialog.getByRole("button", { name: "Give role" }).click();
  await expect(theirs.getByText("Role given")).toBeVisible();
  await expect(theirs.getByText("Librarian")).toBeVisible();

  // The change can be found in the history
  await go(theirs, "Activity");
  await theirs.getByLabel("What happened").selectOption({ label: "Gave a role" });
  await theirs.getByRole("button", { name: "Search", exact: true }).click();
  await expect(theirs.getByText("Role: Librarian")).toBeVisible();
});

test("a custom role, and removing it, take effect at once", async ({ page, browser, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  await go(page, "Roles");
  await page.getByRole("link", { name: "Create role" }).click();
  await page.getByLabel("Role name").fill("Front office");
  await page.getByText("See schools and campuses").click();
  await page.getByText("See staff", { exact: true }).click();
  await page.getByRole("button", { name: "Create role" }).click();
  await expect(page.getByRole("link", { name: "Front office" })).toBeVisible();

  const staff = await addStaff(page, "Front office");
  const theirs = await (await browser.newContext()).newPage();
  await theirs.goto(await mailLink(staff.email, "invitation"));
  await theirs.getByLabel("New password").fill(PASSWORD);
  await theirs.getByRole("button", { name: "Set password and continue" }).click();
  await expect(theirs.getByRole("heading", { name: /^Hello/ })).toBeVisible();
  await go(theirs, "Staff");
  await expect(theirs.getByRole("cell", { name: staff.full_name })).toBeVisible();

  await page.goto(`${site(customer.slug)}/staff/${staff.id}`);
  await page.getByRole("button", { name: /^Remove role/ }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Remove role" }).click();
  await expect(page.getByText("Without a role")).toBeVisible();
  expect((await call(theirs, "GET", "/users")).status).toBe(403);
  await theirs.reload();
  await expect(theirs.getByRole("heading", { name: "Page not found" })).toBeVisible();
});

test("another customer's page looks like one that does not exist", async ({ page, platform, customer }) => {
  const other = await addCustomer(platform);
  await signIn(page, other.slug, other.admin);
  const { id } = await addStaff(page, "Teacher");
  await signIn(page, customer.slug, customer.admin);
  await page.goto(`${site(customer.slug)}/staff/${id}`);
  await expect(page.getByRole("heading", { name: "Page not found" })).toBeVisible();
});
