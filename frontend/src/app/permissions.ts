import type { Me, School } from "../api/client";
import { useMe } from "./session";

/** What to show. The server decides again on every request, so this is never the protection. */
export function can(me: Me, code: string, school?: string, campus?: string): boolean {
  return me.permissions.some(
    (grant) =>
      grant.code === code &&
      (grant.scope_type === "organization" ||
        (school !== undefined &&
          grant.school_id === school &&
          (grant.scope_type === "school" || grant.campus_id === campus))),
  );
}

export const canAnywhere = (me: Me, code: string) => me.permissions.some((g) => g.code === code);

export function usePermissions() {
  const me = useMe();
  return {
    can: (code: string, school?: string, campus?: string) => can(me, code, school, campus),
    canAnywhere: (code: string) => canAnywhere(me, code),
  };
}

export type Place = {
  value: string;
  scope_type: "organization" | "school" | "campus";
  school_id?: string;
  campus_id?: string;
  school?: string;
  campus?: string;
};

/** Places where the person may use a permission, for choosing where a role applies. */
export function placesFor(me: Me, code: string, schools: School[]): Place[] {
  const places: Place[] = [];
  if (can(me, code)) places.push({ value: "organization", scope_type: "organization" });
  for (const school of schools) {
    if (can(me, code, school.id)) {
      places.push({ value: school.id, scope_type: "school", school_id: school.id, school: school.name });
    }
    for (const campus of school.campuses) {
      if (!can(me, code, school.id, campus.id)) continue;
      places.push({
        value: campus.id,
        scope_type: "campus",
        school_id: school.id,
        campus_id: campus.id,
        school: school.name,
        campus: campus.name,
      });
    }
  }
  return places;
}
