import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import type { Assignment } from "../../api/client";
import { useSchools } from "../schools/useSchools";

/** Where a role applies, in words. */
export function usePlaceName() {
  const { t } = useTranslation();
  const schools = useSchools().data ?? [];
  return (a: Pick<Assignment, "scope_type" | "school_id" | "campus_id">) => {
    if (a.scope_type === "organization") return t("places.organization");
    const school = schools.find((s) => s.id === a.school_id);
    if (!school) return t("places.elsewhere");
    if (a.scope_type === "school") return t("places.school", { school: school.name });
    const campus = school.campuses.find((c) => c.id === a.campus_id);
    return t("places.campus", { school: school.name, campus: campus?.name ?? t("places.elsewhere") });
  };
}

type Props = { assignments: Assignment[]; action?: (a: Assignment, place: string) => ReactNode };

export function AssignmentList({ assignments, action }: Props) {
  const place = usePlaceName();
  return (
    <ul className="plain">
      {assignments.map((a) => (
        <li key={a.id}>
          <span>
            <strong>{a.role_name}</strong>
            <span className="hint">{place(a)}</span>
          </span>
          {action?.(a, place(a))}
        </li>
      ))}
    </ul>
  );
}
