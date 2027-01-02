import { expect, test } from "vitest";

import { PATTERNS, symbols } from "../src/features/library/barcode";

const widths = (pattern: string) => [...pattern].map(Number);
const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);

test("the table of Code 128 holds its rules", () => {
  expect(PATTERNS).toHaveLength(107);
  expect(new Set(PATTERNS).size).toBe(107);
  PATTERNS.slice(0, 106).forEach((p) => {
    expect(p).toHaveLength(6);
    expect(sum(widths(p))).toBe(11);
    expect(sum(widths(p).filter((_, i) => i % 2 === 0)) % 2).toBe(0);
  });
  expect(sum(widths(PATTERNS[106] ?? ""))).toBe(13);
});

test("a number gets its start, check and stop symbols", () => {
  // 104 + 44*1 + 17*2 = 182, and 182 mod 103 = 79
  expect(symbols("L1")).toEqual([104, 44, 17, 79, 106]);
});
