import AxeBuilder from "@axe-core/playwright";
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

export async function checkScreen(page: Page, name: string) {
  await expect(page.getByText("Loading", { exact: true })).toHaveCount(0);
  await expect(page.locator("h1, [role=dialog]").first()).toBeVisible();
  for (const colorScheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
    // React Aria's hidden announcer refers to a finished button for 7 seconds, even one that is gone.
    const { violations } = await new AxeBuilder({ page })
      .exclude("[data-live-announcer]")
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

/** Grades and two exams of the year, without a plan. The first exam is over. */
export async function readyExams(page: Page, ready: Awaited<ReturnType<typeof readySchool>>) {
  const url = `/schools/${ready.school.id}`;
  const bands = [["A", 75], ["B", 50], ["C", 33], ["E", 0]].map(([grade, from_percent]) => ({ grade, from_percent, description: null }));
  const scale = await must(page, "POST", `${url}/grading-scales`, { name: "Main", kind: "scholastic", bands });
  const areaScale = await must(page, "POST", `${url}/grading-scales`, {
    name: "Areas", kind: "co_scholastic", bands: ["Good", "Fair"].map((grade) => ({ grade, from_percent: 0, description: null })),
  });
  const area = await must(page, "POST", `${url}/co-scholastic-areas`, { name: "Discipline" });
  const exam = (name: string, from: number, to: number) =>
    must(page, "POST", `/academic-years/${ready.year.id}/exams`, { name, starts_on: day(from), ends_on: day(to), term_id: null });
  return { scale, areaScale, area, half: await exam("Half-yearly", -30, -20), annual: await exam("Annual", 10, 20) };
}

type Scene = Awaited<ReturnType<typeof readyExams>>;

/** English out of 100, and Mathematics as theory and practical. Half-yearly counts 40%. */
export async function readyPlan(page: Page, ready: Awaited<ReturnType<typeof readySchool>>, scene: Scene) {
  const classes = await must(page, "GET", `/academic-years/${ready.year.id}/classes`);
  const subjects: { id: string; name: string }[] = classes[0].subjects;
  const parts = (name: string) =>
    name === "English" ? [{ name: "Theory", maximum: 10_000, pass_mark: null }]
      : [{ name: "Theory", maximum: 8_000, pass_mark: 2_600 }, { name: "Practical", maximum: 2_000, pass_mark: null }];
  await must(page, "PUT", `/academic-years/${ready.year.id}/assessment-plans/${ready.item.id}`, {
    version: 0, scale_id: scene.scale.id, area_scale_id: scene.areaScale.id, area_ids: [scene.area.id], pass_percent: 33, decimals: 0,
    subjects: subjects.map((s) => ({ class_subject_id: s.id, counted: true })),
    exams: [[scene.half, 40], [scene.annual, 60]].map(([exam, weight]) => ({
      exam_id: exam.id, weight, subjects: subjects.map((s) => ({ class_subject_id: s.id, parts: parts(s.name) })),
    })),
  });
  return subjects;
}

/** Enters and submits marks for every subject of one exam, given in the order of the list. */
export async function fillMarks(page: Page, sectionId: string, examId: string, subjects: { id: string }[], given: (number | null)[][]) {
  for (const [n, subject] of subjects.entries()) {
    const url = `/exams/${examId}/sections/${sectionId}/subjects/${subject.id}/marks`;
    const sheet = await must(page, "GET", url);
    const students = sheet.students.map((s: { student_id: string }, i: number) => {
      const percent = given[i]?.[n] ?? null;
      return {
        student_id: s.student_id, version: 0,
        marks: sheet.parts.map((p: { id: string; maximum: number }) => ({
          part_id: p.id, state: percent === null ? "absent" : "mark", value: percent === null ? null : Math.round((p.maximum * percent) / 100),
        })),
      };
    });
    const { sheet: saved } = await must(page, "PUT", url, { students });
    await must(page, "POST", `${url}/submit`, { version: saved.version });
  }
}

export async function publish(page: Page, sectionId: string, examId: string) {
  const { digest } = await must(page, "GET", `/sections/${sectionId}/result-preview?kind=exam&period_id=${examId}`);
  await must(page, "POST", `/sections/${sectionId}/publications`, { kind: "exam", period_id: examId, digest }, { "Idempotency-Key": crypto.randomUUID() });
  return must(page, "GET", `/sections/${sectionId}/report-cards?kind=exam&period_id=${examId}`);
}

export const writeNotice = (page: Page, schoolId: string) =>
  must(page, "PUT", `/schools/${schoolId}/portal-notice`, { number: 0, text: "We keep what we need to teach your child. Ask the office about it." });

/** The main contact of a student with access, a used letter and the notice read, on their own device. */
export async function openLetter(page: Page, slug: string, school_id: string, student: string) {
  const [row] = await must(page, "GET", `/students/${student}/portal-access`);
  await must(page, "PUT", `/students/${student}/guardians/${row.guardian_id}/portal-access`, { version: row.version, fees: true });
  const [letter] = await must(page, "POST", "/portal-letters", { school_id, guardian_ids: [row.guardian_id] });
  const { contacts } = await must(page, "GET", `/students/${student}`);
  const phone: string = contacts.guardians.find((g: { guardian: { id: string } }) => g.guardian.id === row.guardian_id).guardian.phone;
  const own = await (await page.context().browser()!.newContext()).newPage();
  await own.goto(site(slug));
  await must(own, "POST", "/portal-letters/use", { code: letter.code, phone_digits: phone.slice(-4), password: PASSWORD });
  await must(own, "POST", "/family/notice-readings", { school_id, number: 1 });
  await own.goto(site(slug));
  return own;
}

/** Online payment with the invented provider. Its key tells the accounts of customers apart. */
export async function readyPayments(page: Page, schoolId: string, slug: string) {
  const key = `inv_test_${slug}`;
  const { version } = await must(page, "PUT", `/schools/${schoolId}/payment-account`, {
    version: 0, provider: "invented", key_id: key, key_secret: "right-secret", message_secret: "a-long-secret-for-messages",
  });
  await must(page, "PATCH", `/schools/${schoolId}/payment-settings`, { version, online: true, part_payments: true, lowest_amount: 10_000 });
  return key;
}

/** The invented provider transfers every payment of an account, and one that the system does not know. */
export function settle(key: string) {
  const program = `
import sys
from datetime import datetime
from zoneinfo import ZoneInfo
from erp.adapters.payments import invented
with invented.book(sys.argv[1]) as data:
    paid = [(n, p["amount"]) for n, p in data["payments"].items() if p["status"] == "paid"]
    for number, amount in [*paid, ("pay_other", 50_000)]:
        data["lines"].append({
            "settlement": "setl_1", "settled_on": datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat(),
            "bank_reference": "UTR000123", "kind": "payment", "number": number, "amount": amount,
            "charge": amount // 50, "tax": amount // 50 * 18 // 100, "reference": None,
        })
`;
  const options = { cwd: "..", encoding: "utf8" } as const;
  execFileSync("docker", ["compose", "exec", "-T", "api", "python", "-c", program, key], options);
  // The nightly comparison, now.
  const statement = `UPDATE jobs SET run_after = now() WHERE kind = 'read_settlements' AND status = 'queued'
    AND payload->>'account_id' IN (SELECT id::text FROM payment_accounts WHERE key_id = '${key}')`;
  execFileSync("docker", ["compose", "exec", "-T", "db", "psql", "-U", "postgres", "-d", "erp", "-c", statement], options);
}
