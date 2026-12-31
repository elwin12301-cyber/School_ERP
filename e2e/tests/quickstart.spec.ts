import { addCustomer, addStaff, call, expect, go, mailLink, mfaCode, must, PASSWORD, signIn, site, test } from "./support";

// Scenarios 2 to 4 of specs/001-tenant-identity-access/quickstart.md that no other journey covers.

test("scenario 2: being signed in to one customer gives nothing at another", async ({ page, platform, customer }) => {
  const second = await addCustomer(platform);
  await signIn(page, second.slug, second.admin);
  const theirs = await addStaff(page, "Teacher");
  await signIn(page, customer.slug, customer.admin);
  await page.context().clearCookies({ domain: `${second.slug}.localhost` });
  await page.goto(site(second.slug));
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();

  await page.goto(site(customer.slug));
  const real = await call(page, "GET", `/users/${theirs.id}`);
  const invented = await call(page, "GET", "/users/01a2c29f-0000-7000-8000-000000000000");
  expect(real.status).toBe(404);
  expect({ ...real.body, request_id: "" }).toEqual({ ...invented.body, request_id: "" });
});

test("scenario 3: a school administrator cannot reach higher, and the attempts are recorded", async ({ page, browser, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  const staff = await addStaff(page, "School administrator");
  const teacher = await addStaff(page, "Teacher");
  const { body: roles } = await call(page, "GET", "/roles");
  const highest = roles.find((r: { name: string }) => r.name === "Organization administrator");
  const { body: owner } = await call(page, "GET", "/me");

  const theirs = await (await browser.newContext()).newPage();
  await theirs.goto(site(customer.slug));
  const token = (await mailLink(staff.email, "invitation")).split("token=")[1];
  await must(theirs, "POST", "/auth/invitations/accept", { token, new_password: PASSWORD });
  const setup = await must(theirs, "POST", "/me/mfa/enrol");
  await must(theirs, "POST", "/me/mfa/confirm", { code: mfaCode(setup.secret) });
  const body = { role_id: highest.id, scope_type: "organization" };
  expect((await call(theirs, "POST", `/users/${teacher.id}/assignments`, body)).status).toBe(403);
  const reset = await call(theirs, "POST", `/users/${owner.id}/reset-access`);
  expect(reset.status).toBe(404); // someone above them looks like someone who does not exist
  expect((await call(page, "GET", "/me")).status).toBe(200);

  await go(page, "Activity");
  await page.getByLabel("What happened").selectOption({ label: "Tried something not allowed" });
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByText("Permission needed: role.assign").first()).toBeVisible();
  await expect(page.getByText("Permission needed: user.view").first()).toBeVisible();
  await expect(page.getByText("Refused", { exact: true }).first()).toBeVisible();
});

test("scenario 4: an administrator's reset still asks for the code", async ({ page, customer }) => {
  await page.goto(site(customer.slug));
  const identifier = customer.admin.username;
  expect((await call(page, "POST", "/auth/password/forgot", { identifier })).status).toBe(202);
  await page.goto(await mailLink(`admin@${customer.slug}.example.com`, "reset-password"));
  await page.getByLabel("New password").fill("Copper-Window-Seven-88");
  await page.getByRole("button", { name: "Save password" }).click();
  await page.getByLabel("Username or email address").fill(identifier);
  await page.getByLabel("Password", { exact: true }).fill("Copper-Window-Seven-88");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Enter your code" })).toBeVisible();
  expect((await call(page, "GET", "/users")).status).toBe(403);
});
