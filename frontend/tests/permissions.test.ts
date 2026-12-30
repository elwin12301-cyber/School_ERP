import { expect, test } from "vitest";

import type { Me, School } from "../src/api/client";
import { can, placesFor } from "../src/app/permissions";

const grant = (scope_type: "organization" | "school" | "campus", school?: string, campus?: string) => ({
  code: "role.assign",
  scope_type,
  school_id: school ?? null,
  campus_id: campus ?? null,
});
const person = (...permissions: ReturnType<typeof grant>[]) => ({ permissions }) as unknown as Me;
const campus = (id: string, school_id: string) => ({ id, school_id, name: id, location: null, status: "active" as const });
const schools: School[] = [
  { id: "a", name: "A", status: "active", campuses: [campus("a1", "a"), campus("a2", "a")] },
  { id: "b", name: "B", status: "active", campuses: [campus("b1", "b")] },
];
const values = (me: Me) => placesFor(me, "role.assign", schools).map((p) => p.value);

test("a wider grant covers the places inside it, and nothing beside it", () => {
  expect(can(person(grant("organization")), "role.assign", "a", "a1")).toBe(true);
  expect(can(person(grant("school", "a")), "role.assign", "a", "a1")).toBe(true);
  expect(can(person(grant("school", "a")), "role.assign", "b")).toBe(false);
  expect(can(person(grant("school", "a")), "role.assign")).toBe(false);
  expect(can(person(grant("campus", "a", "a1")), "role.assign", "a", "a2")).toBe(false);
  expect(can(person(grant("campus", "a", "a1")), "role.assign", "a")).toBe(false);
  expect(can(person(grant("organization")), "user.view")).toBe(false);
});

test("places offered when giving a role", () => {
  expect(values(person(grant("organization")))).toEqual(["organization", "a", "a1", "a2", "b", "b1"]);
  expect(values(person(grant("school", "a")))).toEqual(["a", "a1", "a2"]);
  expect(values(person(grant("campus", "b", "b1")))).toEqual(["b1"]);
  expect(values(person())).toEqual([]);
});
