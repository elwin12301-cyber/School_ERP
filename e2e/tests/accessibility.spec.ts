import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";

import { addStaff, call, expect, mfaCode, signIn, site, test } from "./support";

async function checkScreen(page: Page, name: string) {
  await expect(page.getByText("Loading", { exact: true })).toHaveCount(0);
  await expect(page.locator("h1, [role=dialog]").first()).toBeVisible();
  for (const colorScheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
    const { violations } = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    const found = violations.map((v) => `${v.id}: ${v.nodes.slice(0, 3).map((n) => `${n.html} ${n.failureSummary}`).join("; ")}`);
    expect.soft(found, `${name}, ${colorScheme}`).toEqual([]);
  }
  const wide = () =>
    page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect.soft(await wide(), `${name} scrolls sideways`).toBeLessThanOrEqual(0);

  // Other languages run right to left, or need much longer words. The page is thrown away after.
  await page.evaluate(() => {
    document.documentElement.dir = "rtl";
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const text = walker.currentNode.textContent ?? "";
      if (/\S/.test(text)) walker.currentNode.textContent = `${text} ${text}`;
    }
  });
  expect.soft(await wide(), `${name} breaks with long right-to-left text`).toBeLessThanOrEqual(0);
}

test("screens before signing in", async ({ page, customer }) => {
  for (const path of ["/", "/forgot-password", "/invitation#token=x", "/reset-password#token=x", "/verify-email#token=x", "/google#error=failed"]) {
    await page.goto("about:blank");
    await page.goto(site(customer.slug) + path);
    await checkScreen(page, path);
  }
  await page.goto(site("no-such-customer"));
  await checkScreen(page, "unknown address");
});

test("customer screens", async ({ page, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  const staff = await addStaff(page, "Teacher");
  const roles = (await call(page, "GET", "/roles")).body;
  for (const path of ["/", "/staff", "/staff/new", `/staff/${staff.id}`, "/roles", `/roles/${roles[0].id}`, "/roles/new", "/schools", "/organization", "/activity", "/account", "/missing"]) {
    await page.goto(site(customer.slug) + path);
    await checkScreen(page, path);
  }
  const dialogs: [string, string | RegExp][] = [
    ["/schools", "Add school"],
    ["/schools", /^Edit Main Campus/],
    [`/staff/${staff.id}`, "Give role"],
    [`/staff/${staff.id}`, "Cancel invitation"],
    ["/account", "Use a new phone or app"],
  ];
  for (const [path, button] of dialogs) {
    await page.goto(site(customer.slug) + path);
    await page.getByRole("button", { name: button }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await checkScreen(page, `${path} ${button}`);
  }
});

test("platform screens", async ({ platform, customer }) => {
  const found = await call(platform, "GET", `/platform/organizations?q=${customer.slug}`);
  for (const path of ["/", "/customers", "/customers/new", `/customers/${found.body.items[0].id}`, "/platform-activity"]) {
    await platform.goto(site("admin") + path);
    await checkScreen(platform, path);
  }
  await platform.goto(site("admin"));
});

test("signing in and adding a colleague with the keyboard alone", async ({ page, customer, isMobile }) => {
  test.skip(isMobile, "keyboard journey runs on desktop");
  const tabTo = async (name: string | RegExp) => {
    for (let n = 0; n < 60; n++) {
      await page.keyboard.press("Tab");
      const found = await page.evaluate(() => {
        const e = document.activeElement as HTMLInputElement | null;
        return e?.labels?.[0]?.innerText || e?.getAttribute("aria-label") || e?.innerText || "";
      });
      if (typeof name === "string" ? found.trim().startsWith(name) : name.test(found)) return;
    }
    throw new Error(`cannot reach ${name} with Tab`);
  };
  await page.goto(site(customer.slug));
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await tabTo("Username");
  await page.keyboard.type(customer.admin.username);
  await tabTo("Password");
  await page.keyboard.type(customer.admin.password);
  await page.keyboard.press("Enter");
  await expect(page.getByLabel("Authenticator or recovery code")).toBeFocused();
  await page.keyboard.type(mfaCode(customer.admin.secret ?? "", 1));
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: /^Hello/ })).toBeVisible();

  await tabTo("Add staff member");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Add staff member" })).toBeFocused();
  await tabTo("Full name");
  await page.keyboard.type("Meena Kumari");
  await tabTo("Username");
  await page.keyboard.type("meena");
  await tabTo("Role");
  await page.keyboard.type("Teacher");
  await tabTo("Where the role applies");
  await page.keyboard.type("Hill School, all");
  await tabTo("Add staff member");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Meena Kumari is added" })).toBeVisible();

  // A dialog keeps focus inside, closes with Escape and returns focus.
  await tabTo("Open their page");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: "Give role" })).toBeVisible();
  await tabTo("Give role");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog")).toBeVisible();
  for (let n = 0; n < 8; n++) await page.keyboard.press("Tab");
  expect(await page.evaluate(() => Boolean(document.activeElement?.closest("[role=dialog]")))).toBe(true);
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Give role" })).toBeFocused();
});
