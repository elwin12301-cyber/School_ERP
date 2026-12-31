import { execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";

import { type Browser, expect, type Page, test as base } from "@playwright/test";
import { generateSync } from "otplib";

export const PASSWORD = "Mango-Ladder-Quiet-42";
const MAIL = "http://127.0.0.1:8025/api/v1";
export const unique = (prefix = "t") => prefix + randomBytes(5).toString("hex");
export const site = (slug: string) => `http://${slug}.localhost:8080`;

/** Each code works once, so a second sign-in within 30 seconds uses the next code. */
export const mfaCode = (secret: string, steps = 0) =>
  generateSync({ secret, epoch: Math.floor(Date.now() / 1000) + steps * 30 });

export type Account = { username: string; password: string; secret?: string };
export type Customer = { slug: string; name: string; admin: Account };

export async function call(page: Page, method: string, path: string, body?: unknown, extra: Record<string, string> = {}) {
  return page.evaluate(
    async ([method, path, body, extra]) => {
      const response = await fetch(`/api/v1${path}`, {
        method,
        headers: { ...extra, ...(body ? { "Content-Type": "application/json" } : {}) },
        body: body ? JSON.stringify(body) : undefined,
      });
      const text = await response.text();
      return { status: response.status, body: text ? JSON.parse(text) : null };
    },
    [method, path, body, extra] as const,
  );
}

export async function must(page: Page, method: string, path: string, body?: unknown, extra?: Record<string, string>) {
  const answer = await call(page, method, path, body, extra);
  expect(answer.status, `${method} ${path}: ${JSON.stringify(answer.body)}`).toBeLessThan(300);
  return answer.body;
}

/** The link in the newest email to an address. */
export async function mailLink(to: string, path: string): Promise<string> {
  let link = "";
  await expect(async () => {
    const found = await (await fetch(`${MAIL}/search?query=${encodeURIComponent(`to:"${to}"`)}`)).json();
    for (const { ID } of found.messages) {
      const message = await (await fetch(`${MAIL}/message/${ID}`)).json();
      link = message.Text.match(new RegExp(`http://\\S+/${path}#token=[\\w.-]+`))?.[0] ?? "";
      if (link) break;
    }
    expect(link).not.toBe("");
  }).toPass({ timeout: 30_000 });
  return link;
}

export function createPlatformAdmin(): Account {
  const username = unique("op");
  const output = execFileSync(
    "docker",
    ["compose", "exec", "-T", "api", "erp", "create-platform-admin", "--username", username,
      "--name", "Platform Tester", "--operator", "Playwright", "--reason", "Automated browser test"],
    { cwd: "..", encoding: "utf8" },
  );
  return { username, password: output.trim().split(/\s+/).at(-1) ?? "" };
}

/** Signs in on the screen, including the code when the account has one. */
export async function signIn(page: Page, slug: string, who: Account, steps = 1) {
  await page.goto(site(slug));
  await page.getByLabel("Username or email address").fill(who.username);
  await page.getByLabel("Password", { exact: true }).fill(who.password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  if (who.secret) {
    await page.getByLabel("Authenticator or recovery code").fill(mfaCode(who.secret, steps));
    await page.getByRole("button", { name: "Continue" }).click();
  }
  await expect(page.getByRole("heading", { name: /^Hello/ })).toBeVisible();
}

export async function enrol(page: Page) {
  const { secret } = await must(page, "POST", "/me/mfa/enrol");
  await must(page, "POST", "/me/mfa/confirm", { code: mfaCode(secret) });
  return secret as string;
}

export async function addCustomer(platform: Page, slug = unique(), name = `Trust ${slug}`, school = "Hill School"): Promise<Customer> {
  const email = `admin@${slug}.example.com`;
  await must(platform, "POST", "/platform/organizations", {
    name, slug, school_name: school, campus_name: "Main Campus",
    administrator: { full_name: "Asha Rao", username: "asha", email },
  });
  const link = await mailLink(email, "invitation");
  const page = await (await platform.context().browser()!.newContext()).newPage();
  await page.goto(site(slug));
  const token = link.split("token=")[1];
  await must(page, "POST", "/auth/invitations/accept", { token, new_password: PASSWORD });
  const secret = await enrol(page);
  await page.context().close();
  return { slug, name, admin: { username: "asha", password: PASSWORD, secret } };
}

async function platformPage(browser: Browser): Promise<Page> {
  const account = createPlatformAdmin();
  const page = await (await browser.newContext()).newPage();
  await page.goto(site("admin"));
  const { username: identifier, password } = account;
  await must(page, "POST", "/auth/sign-in", { identifier, password });
  await must(page, "PUT", "/me/password", { new_password: PASSWORD });
  await enrol(page);
  await page.goto(site("admin"));
  return page;
}

/** `platform`: a signed-in platform administrator. `customer`: a new customer for each test. */
export const test = base.extend<{ customer: Customer }, { platform: Page }>({
  platform: [
    async ({ browser }, use) => {
      const page = await platformPage(browser);
      await use(page);
      await page.context().close();
    },
    { scope: "worker" },
  ],
  customer: async ({ platform }, use) => use(await addCustomer(platform)),
});

export async function openMenu(page: Page) {
  await expect(page.locator(".board")).toBeVisible();
  const menu = page.getByRole("button", { name: "Menu" });
  if ((await menu.isVisible()) && (await menu.getAttribute("aria-expanded")) !== "true") await menu.click();
}

export async function go(page: Page, link: string) {
  await openMenu(page);
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: link, exact: true }).click();
}

/** Adds a member of staff through the API, for tests about something else. */
export async function addStaff(page: Page, role: string, place: "organization" | "school" = "school", campusId?: string) {
  const roles = await must(page, "GET", "/roles");
  const [school] = await must(page, "GET", "/schools");
  const username = unique("staff");
  const email = `${username}@example.com`;
  const scope = campusId ? { scope_type: "campus", school_id: school.id, campus_id: campusId }
    : place === "school" ? { scope_type: "school", school_id: school.id } : { scope_type: "organization" };
  const { user } = await must(page, "POST", "/users", {
    full_name: `Staff ${username}`, username, email,
    assignments: [{ role_id: roles.find((r: { name: string }) => r.name === role).id, ...scope }],
  });
  return { id: user.id as string, username, email, full_name: `Staff ${username}` };
}

/** A date near today, as the API writes it. */
export const day = (offset: number) => {
  const date = new Date();
  date.setDate(date.getDate() + offset);
  return date.toLocaleDateString("sv-SE");
};

/** A current year with Class 8, English and Mathematics, and section A. */
export async function readySchool(page: Page) {
  const [school] = await must(page, "GET", "/schools");
  const url = `/schools/${school.id}`;
  const year = await must(page, "POST", `${url}/academic-years`, {
    name: "This year", starts_on: day(-100), ends_on: day(200),
  });
  await must(page, "POST", `/academic-years/${year.id}/make-current`, { version: 1, closes_year_id: null });
  await must(page, "POST", `${url}/boards`, { name: "CBSE" });
  const [item] = await must(page, "POST", `${url}/classes`, { names: ["Class 8"] });
  const subjects = await must(page, "POST", `${url}/subjects`, {
    subjects: [{ name: "English" }, { name: "Mathematics" }],
  });
  const inYear = `/academic-years/${year.id}/classes/${item.id}`;
  await must(page, "PUT", `${inYear}/subjects`, {
    version: 0,
    subjects: subjects.map((s: { id: string }) => ({ subject_id: s.id, requirement: "compulsory" })),
  });
  const [section] = await must(page, "POST", `/academic-years/${year.id}/sections`, {
    class_id: item.id, campus_id: school.campuses[0].id, sections: [{ name: "A" }],
  });
  return { school, year, item, section, classPath: `/academics/years/${year.id}/classes/${item.id}` };
}

export { expect };

/** A member of staff who has accepted the invitation and is signed in on their own device. */
export async function staffPage(page: Page, slug: string, role: string) {
  const person = await addStaff(page, role);
  const link = await mailLink(person.email, "invitation");
  const own = await (await page.context().browser()!.newContext()).newPage();
  await own.goto(site(slug));
  await must(own, "POST", "/auth/invitations/accept", { token: link.split("token=")[1], new_password: PASSWORD });
  if (["Principal", "Accountant"].includes(role)) await enrol(own);
  return { ...person, page: own };
}

/** Adds invented students to a section. */
export async function addStudents(page: Page, section: { id: string; campus_id: string }, names: string[]) {
  const [school] = await must(page, "GET", "/schools");
  const added: { id: string; full_name: string }[] = [];
  for (const [i, full_name] of names.entries()) {
    added.push(await must(page, "POST", `/schools/${school.id}/students`, {
      full_name, born_on: `2015-06-${10 + i}`, gender: "female", joined_on: day(-50), campus_id: section.campus_id,
      section_id: section.id,
      guardians: [{ relationship: "mother", guardian: { full_name: `Parent ${i}`, phone: `900000000${i}` } }],
    }));
  }
  return added;
}

/** Tuition of 1,000 rupees in two instalments for Class 8, set but not charged. The first is overdue. */
export async function readyFees(page: Page, ready: Awaited<ReturnType<typeof readySchool>>) {
  const plan = `/academic-years/${ready.year.id}/fee-plan`;
  const tuition = await must(page, "POST", `/schools/${ready.school.id}/fee-heads`, { name: "Tuition", applies_to: "everyone" });
  const { instalments, version } = await must(page, "PUT", `${plan}/instalments`, {
    version: 0, instalments: [{ name: "Term 1", due_on: day(-20) }, { name: "Term 2", due_on: day(60) }],
  });
  await must(page, "PUT", `${plan}/classes/${ready.item.id}`, {
    version, amounts: instalments.map((i: { id: string }) => ({ fee_head_id: tuition.id, instalment_id: i.id, amount: 100_000 })),
  });
  return { tuition, instalments };
}

export const chargeClass = (page: Page, ready: Awaited<ReturnType<typeof readySchool>>) =>
  must(page, "POST", `/campuses/${ready.section.campus_id}/fee-charges`, { year_id: ready.year.id, class_id: ready.item.id });
