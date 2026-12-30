import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { api, type AssignmentCreate, type Me, type School, send } from "../../api/client";
import { can, placesFor } from "../../app/permissions";
import { useMe } from "../../app/session";
import { SelectField } from "../../components";
import { useSchools } from "../schools/useSchools";
import { usePlaceName } from "./AssignmentList";

export const useRoles = () =>
  useQuery({ queryKey: ["roles"], queryFn: () => send(api.GET("/roles")) });

/** Builds the request from the two choices below. */
export function chosenAssignment(values: Record<string, string>, me: Me, schools: School[]): AssignmentCreate {
  const place = placesFor(me, "role.assign", schools).find((p) => p.value === values.place);
  return {
    role_id: values.role_id ?? "",
    scope_type: place?.scope_type ?? "organization",
    ...(place?.school_id ? { school_id: place.school_id } : {}),
    ...(place?.campus_id ? { campus_id: place.campus_id } : {}),
  };
}

/** `prefix` is where the server reports errors, for example "assignments.0." when adding a person. */
export function AssignmentFields({ prefix = "" }: { prefix?: string }) {
  const { t } = useTranslation();
  const me = useMe();
  const schools = useSchools().data ?? [];
  const placeName = usePlaceName();
  const places = placesFor(me, "role.assign", schools);
  // Hide roles that hold more than this person has anywhere. The server makes the real decision.
  const active = (useRoles().data ?? []).filter((r) => r.status === "active");
  const roles = active.filter((r) =>
    r.permissions.every((p) => places.some((at) => can(me, p, at.school_id, at.campus_id))),
  );
  const hidden = active.filter((r) => !roles.includes(r)).map((r) => r.name);
  return (
    <>
      <SelectField
        name="role_id"
        errorName={`${prefix}role_id`}
        label={t("users.role")}
        hint={hidden.length ? t("users.rolesHidden", { roles: hidden.join(", ") }) : undefined}
        required
        defaultValue=""
        options={[{ value: "", label: t("users.chooseRole") }, ...roles.map((r) => ({ value: r.id, label: r.name }))]}
      />
      <SelectField
        name="place"
        errorName={`${prefix}scope_type`}
        label={t("users.place")}
        hint={t("users.placeHint")}
        required
        defaultValue=""
        options={[
          { value: "", label: t("users.choosePlace") },
          ...places.map((p) => ({
            value: p.value,
            label: placeName({
              scope_type: p.scope_type,
              school_id: p.school_id ?? null,
              campus_id: p.campus_id ?? null,
            }),
          })),
        ]}
      />
    </>
  );
}
