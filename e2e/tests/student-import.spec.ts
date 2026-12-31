import { execFileSync } from "node:child_process";

import { expect, go, readySchool, signIn, test } from "./support";

/** An .xlsx file made by the server's own library. */
function workbook(rows: string[][]): Buffer {
  const code = [
    "import sys, json, io, openpyxl",
    "book = openpyxl.Workbook()",
    "[book.active.append(r) for r in json.load(sys.stdin)]",
    "out = io.BytesIO(); book.save(out); sys.stdout.buffer.write(out.getvalue())",
  ].join("\n");
  return execFileSync("docker", ["compose", "exec", "-T", "api", "python", "-c", code], {
    cwd: "..", input: JSON.stringify(rows),
  });
}

const HEAD = ["Student name", "Date of birth", "Gender", "Joining date", "Class", "Section",
  "Guardian 1 name", "Guardian 1 relationship", "Guardian 1 phone"];
const row = (name: string, born: string, phone = "9876543210") =>
  [name, born, "Female", "2024-04-01", "Class 8", "A", "Meena Kumar", "Mother", phone];

test("a file is checked, corrected and saved", async ({ page, customer }) => {
  await signIn(page, customer.slug, customer.admin);
  await readySchool(page);
  await go(page, "Students");
  await page.getByRole("link", { name: "Load from a file" }).click();
  const template = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download template" }).click();
  expect((await template).suggestedFilename()).toBe("student-template.xlsx");

  const upload = async (rows: string[][]) => {
    await page.getByLabel("Your file").setInputFiles({
      name: "students.xlsx",
      mimeType: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      buffer: workbook([HEAD, ...rows]),
    });
    await page.getByRole("button", { name: "Check file" }).click();
  };
  await upload([row("Kavya Kumar", "someday"), row("Arjun Kumar", "2017-01-05", "12")]);
  await expect(page.getByText("2 problems. Nothing was saved.")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("row").filter({ hasText: "Date of birth" })).toContainText("2");
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/import.png`, fullPage: true });

  await upload([row("Kavya Kumar", "2015-06-21"), row("Arjun Kumar", "2017-01-05")]);
  await expect(page.getByText("The same guardian?")).toBeVisible({ timeout: 30_000 });
  await page.getByRole("button", { name: "Save 2 students" }).click();
  await expect(page.getByText("Everything was saved.")).toBeVisible({ timeout: 30_000 });
  await page.getByRole("link", { name: "Back to students" }).click();
  await expect(page.getByRole("row").filter({ hasText: "Arjun Kumar" })).toContainText("Class 8");
});
