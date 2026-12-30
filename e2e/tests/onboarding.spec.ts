import { createPlatformAdmin, expect, go, mailLink, mfaCode, PASSWORD, site, test, unique } from "./support";
import type { Page } from "@playwright/test";

async function setUpMfa(page: Page) {
  await page.getByRole("button", { name: "Set up two-step verification" }).click();
  const secret = await page.getByLabel("Authenticator key").innerText();
  await page.getByLabel("6-digit code from the app").fill(mfaCode(secret));
  await page.getByRole("button", { name: "Turn on" }).click();
  await expect(page.locator(".codes li")).toHaveCount(10);
  await page.getByRole("button", { name: "I have saved them" }).click();
  await expect(page.getByRole("heading", { name: /^Hello/ })).toBeVisible();
}

test("a customer is onboarded and its administrator starts work", async ({ page, browser }) => {
  // The platform administrator's own first sign-in
  const operator = createPlatformAdmin();
  await page.goto(site("admin"));
  await page.getByLabel("Username or email address").fill(operator.username);
  await page.getByLabel("Password", { exact: true }).fill(operator.password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByLabel("New password").fill(PASSWORD);
  await page.getByRole("button", { name: "Save password" }).click();
  await setUpMfa(page);

  const slug = unique();
  const email = `first@${slug}.example.com`;
  await page.getByRole("link", { name: "Onboard a customer" }).click();
  await page.getByLabel("Organization name").fill("Example Trust");
  await page.getByLabel("Web address").fill("admin");
  await page.getByLabel("First school").fill("Hill School");
  await page.getByLabel("First campus").fill("Main Campus");
  await page.getByLabel("Full name").fill("Asha Rao");
  await page.getByLabel("Username").fill("asha");
  await page.getByLabel("Email address").fill(email);
  await page.getByRole("button", { name: "Onboard a customer" }).click();
  await expect(page.getByText("This address is reserved. Choose another.")).toBeVisible();
  await page.getByLabel("Web address").fill(slug);
  await page.getByRole("button", { name: "Onboard a customer" }).click();
  await expect(page.getByRole("heading", { name: "Example Trust is ready" })).toBeVisible();

  // The customer's first administrator, in another browser
  const link = await mailLink(email, "invitation");
  expect(link.startsWith(`${site(slug)}/`)).toBe(true);
  const theirs = await (await browser.newContext()).newPage();
  await theirs.goto(link);
  await expect(theirs.getByRole("heading", { name: "Join Example Trust" })).toBeVisible();
  await theirs.getByLabel("New password").fill("password12345");
  await theirs.getByRole("button", { name: "Set password and continue" }).click();
  await expect(theirs.getByText(/too easy to guess/)).toBeVisible();
  await theirs.getByLabel("New password").fill(PASSWORD);
  await theirs.getByRole("button", { name: "Set password and continue" }).click();
  await setUpMfa(theirs);
  await go(theirs, "Schools");
  await expect(theirs.getByRole("heading", { name: "Hill School" })).toBeVisible();
  await go(theirs, "Settings");
  await theirs.getByLabel("Organization name").fill("Example Trust, Chennai");
  await theirs.getByRole("button", { name: "Save settings" }).click();
  await expect(theirs.getByText("Settings saved")).toBeVisible();

  // The link works once
  const again = await (await browser.newContext()).newPage();
  await again.goto(link);
  await again.getByLabel("New password").fill(PASSWORD);
  await again.getByRole("button", { name: "Set password and continue" }).click();
  await expect(again.getByRole("alert")).toContainText("no longer valid");
});

test("suspending a customer stops access, and restoring brings it back", async ({ page, platform, customer }) => {
  const { signIn } = await import("./support");
  await signIn(page, customer.slug, customer.admin);
  await platform.goto(site("admin"));
  await go(platform, "Customers");
  await platform.getByLabel("Name or web address").fill(customer.slug);
  await platform.getByRole("button", { name: "Search" }).click();
  await platform.getByRole("link", { name: customer.name }).click();
  await platform.getByRole("button", { name: "Suspend customer" }).click();
  await platform.getByLabel("Reason").fill("Contract ended");
  await platform.getByRole("button", { name: "Suspend now" }).click();
  await expect(platform.getByRole("button", { name: "Restore customer" })).toBeVisible();

  await go(page, "Staff");
  await expect(page.getByRole("heading", { name: "Access is suspended" })).toBeVisible();

  await platform.getByRole("button", { name: "Restore customer" }).click();
  await platform.getByLabel("Reason").fill("Contract renewed");
  await platform.getByRole("button", { name: "Restore now" }).click();
  await expect(platform.getByRole("button", { name: "Suspend customer" })).toBeVisible();
  await page.goto(site(customer.slug));
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
});
