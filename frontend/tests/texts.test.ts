import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { expect, test } from "vitest";

import { ACTIONS } from "../src/features/audit/actions";
import english from "../src/locales/en/common.json";

const files = readdirSync("src", { recursive: true, encoding: "utf8" })
  .filter((f) => /\.tsx?$/.test(f) && !f.endsWith(".d.ts"))
  .map((f) => [f, readFileSync(join("src", f), "utf8")] as const);

function has(key: string) {
  const find = (path: string) =>
    path.split(".").reduce<unknown>((o, k) => (o as Record<string, unknown> | undefined)?.[k], english);
  // A list holds suggestions, such as common names of documents.
  return Array.isArray(find(key)) || typeof find(key) === "string" || typeof find(`${key}_other`) === "string";
}

test("every text used in the code exists in English", () => {
  const missing: string[] = [];
  for (const [file, code] of files) {
    // Every quoted string that names a group of texts, wherever it is used.
    const groups = Object.keys(english).join("|");
    for (const [, key = ""] of code.matchAll(new RegExp(`"((?:${groups})\\.[A-Za-z_.-]+)"`, "g"))) {
      const permission = /^(organization|school|campus|user|role|audit|platform|academic|section|teaching|student|attendance|fee|exam|mark|result|transport|trip|library)\.[a-z_]+$/.test(key);
      // Permission codes look like text names, but are compared, not shown.
      if (!has(key) && !permission && !file.includes("actions")) missing.push(`${file}: ${key}`);
    }
  }
  expect(missing).toEqual([]);
});

test("every recorded action has a readable name", () => {
  const names = english.audit.actions as Record<string, string>;
  expect(ACTIONS.filter((a) => !names[a.replace(".", "_")])).toEqual([]);
});

test("no visible text is written directly in the screens", () => {
  const found = files.flatMap(([file, code]) =>
    [...code.matchAll(/>\s*([A-Z][a-z]+(?: [a-z]+)+)\s*</g)].map((m) => `${file}: ${m[1]}`),
  );
  expect(found).toEqual([]);
});
