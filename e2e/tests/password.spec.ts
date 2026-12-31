import { addStaff, call, expect, mailLink, PASSWORD, signIn, site, test } from "./support";

const NEW = "Copper-Window-Seven-88";

test("blocked after wrong passwords, then back in through the email link", async ({ page, browser, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  const staff = await addStaff(page, "Teacher");
  const theirs = await (await browser.newContext()).newPage();
  await theirs.goto(await mailLink(staff.email, "invitation"));
  await theirs.getByLabel("New password").fill(PASSWORD);
  await theirs.getByRole("button", { name: "Set password and continue" }).click();
  await expect(theirs.getByRole("heading", { name: /^Hello/ })).toBeVisible();
  await expect(theirs.getByRole("link", { name: "Staff", exact: true })).toHaveCount(0);

  const other = await (await browser.newContext()).newPage();
  await other.goto(site(customer.slug));
  for (let n = 0; n < 6; n++) {
    await other.getByLabel("Username or email address").fill(staff.username);
    await other.getByLabel("Password", { exact: true }).fill(n < 5 ? "wrong" : PASSWORD);
    const answered = other.waitForResponse("**/auth/sign-in");
    await other.getByRole("button", { name: "Sign in", exact: true }).click();
    await answered;
    await expect(other.getByRole("alert")).toBeVisible();
  }
  await expect(other.getByRole("alert")).toContainText("Too many failed attempts");

  await other.getByRole("link", { name: "Forgot your password?" }).click();
  // Both pages have a field with this name.
  await expect(other.getByRole("heading", { name: "Get back into your account" })).toBeVisible();
  await other.getByLabel("Username or email address").fill(staff.username);
  await other.getByRole("button", { name: "Email me a reset link" }).click();
  await expect(other.getByRole("heading", { name: "Check your email" })).toBeVisible();
  await other.goto(await mailLink(staff.email, "reset-password"));
  await other.getByLabel("New password").fill(NEW);
  await other.getByRole("button", { name: "Save password" }).click();
  await expect(other.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await signIn(other, customer.slug, { username: staff.username, password: NEW });
  expect((await call(theirs, "GET", "/me")).status).toBe(401);
});

test("staff without email get a temporary password", async ({ page, browser, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  await page.getByRole("link", { name: "Add staff member" }).click();
  await page.getByLabel("Full name").fill("Ravi Kumar");
  await page.getByLabel("Username").fill("ravi.driver");
  await page.getByLabel("Role", { exact: true }).selectOption({ label: "Transport staff" });
  await page.getByLabel("Where the role applies").selectOption({ label: "Hill School, Main Campus" });
  await page.getByRole("button", { name: "Add staff member" }).click();
  const temporary = await page.getByLabel("Temporary password").innerText();

  const theirs = await (await browser.newContext()).newPage();
  await theirs.goto(site(customer.slug));
  await theirs.getByLabel("Username or email address").fill("ravi.driver");
  await theirs.getByLabel("Password", { exact: true }).fill(temporary);
  await theirs.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(theirs.getByRole("heading", { name: "Replace your temporary password" })).toBeVisible();
  // Reloading must not lose the required step.
  await theirs.reload();
  await theirs.getByLabel("New password").fill(NEW);
  await theirs.getByRole("button", { name: "Save password" }).click();
  await expect(theirs.getByText("Hill School, Main Campus")).toBeVisible();
});

test("signing out everywhere", async ({ page, browser, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  const staff = await addStaff(page, "Teacher");
  const first = await (await browser.newContext()).newPage();
  await first.goto(await mailLink(staff.email, "invitation"));
  await first.getByLabel("New password").fill(PASSWORD);
  await first.getByRole("button", { name: "Set password and continue" }).click();
  await expect(first.getByRole("heading", { name: /^Hello/ })).toBeVisible();
  const second = await (await browser.newContext()).newPage();
  await signIn(second, customer.slug, { username: staff.username, password: PASSWORD });
  await second.getByRole("link", { name: /^Your account/ }).click();
  await second.getByRole("button", { name: "Sign out everywhere" }).click();
  await expect(second.getByRole("heading", { name: "Sign in" })).toBeVisible();
  expect((await call(first, "GET", "/me")).status).toBe(401);
});
