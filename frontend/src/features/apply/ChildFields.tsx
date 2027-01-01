import { useState } from "react";
import { useTranslation } from "react-i18next";

import type { ApplicationSend } from "../../api/client";
import { Button, FieldGroup, SelectField, TextField } from "../../components";

export type Start = Partial<Omit<ApplicationSend, "round_class_id" | "is_parent" | "notice_number">>;
type Guardian = NonNullable<ApplicationSend["guardians"]>[number];

const RELATIONSHIPS = ["mother", "father", "guardian"] as const;
const GENDERS = ["female", "male", "other"] as const;
const TEXTS = ["previous_school", "previous_class", "address", "mother_tongue", "nationality"] as const;
const LONG = new Set<string>(["address", "previous_school"]);

/** The child and the parents, asked the same way of families and at the office. */
export function ChildFields({ now, socialCategory }: { now?: Start; socialCategory: boolean }) {
  const { t } = useTranslation();
  const [count, setCount] = useState(Math.max(1, now?.guardians?.length ?? 1));
  return (
    <>
      <TextField name="full_name" label={t("apply.child.full_name")} hint={t("apply.child.full_name_hint")} defaultValue={now?.full_name} isRequired maxLength={200} />
      <TextField name="born_on" type="date" label={t("apply.child.born_on")} defaultValue={now?.born_on} isRequired />
      <SelectField
        name="gender"
        label={t("apply.child.gender")}
        required
        defaultValue={now?.gender ?? ""}
        options={[{ value: "", label: t("apply.choose") }, ...GENDERS.map((g) => ({ value: g, label: t(`apply.genders.${g}`) }))]}
      />
      {Array.from({ length: count }, (_, i) => (
        <GuardianFields key={i} index={i} now={now?.guardians?.[i]} />
      ))}
      {count < 4 && (
        <div>
          <Button onPress={() => setCount(count + 1)}>{t("apply.guardian.add")}</Button>
        </div>
      )}
      {TEXTS.map((name) => (
        <TextField key={name} name={name} label={t(`apply.child.${name}`)} defaultValue={now?.[name] ?? ""} maxLength={LONG.has(name) ? 500 : 100} />
      ))}
      {socialCategory && (
        <TextField name="social_category" label={t("apply.child.social_category")} defaultValue={now?.social_category ?? ""} maxLength={100} />
      )}
    </>
  );
}

function GuardianFields({ index, now }: { index: number; now?: Guardian }) {
  const { t } = useTranslation();
  const name = (field: string) => `guardian${index}_${field}`;
  return (
    <FieldGroup legend={t("apply.guardian.title", { number: index + 1 })} errorName={index ? "" : "guardians"} columns={false}>
      <TextField name={name("name")} label={t("apply.guardian.name")} defaultValue={now?.name} isRequired={index === 0} maxLength={200} />
      <SelectField
        name={name("relationship")}
        label={t("apply.guardian.relationship")}
        defaultValue={now?.relationship ?? (index === 1 ? "father" : "mother")}
        options={RELATIONSHIPS.map((r) => ({ value: r, label: t(`apply.relationships.${r}`) }))}
      />
      <TextField name={name("phone")} type="tel" label={t("apply.guardian.phone")} defaultValue={now?.phone} isRequired={index === 0} maxLength={20} />
      <TextField name={name("email")} type="email" label={t("apply.guardian.email")} defaultValue={now?.email ?? ""} maxLength={254} />
      <TextField name={name("occupation")} label={t("apply.guardian.occupation")} defaultValue={now?.occupation ?? ""} maxLength={200} />
    </FieldGroup>
  );
}

/** The values of the form, as the API takes them. A guardian without a name is left out. */
export function childValues(v: Record<string, string>) {
  const optional = (name: string) => v[name]?.trim() || null;
  const guardians = [0, 1, 2, 3]
    .filter((i) => v[`guardian${i}_name`]?.trim())
    .map((i) => ({
      name: v[`guardian${i}_name`] ?? "",
      relationship: (v[`guardian${i}_relationship`] ?? "mother") as Guardian["relationship"],
      phone: v[`guardian${i}_phone`] || "-",
      email: optional(`guardian${i}_email`),
      occupation: optional(`guardian${i}_occupation`),
      is_main: i === 0,
    }));
  return {
    full_name: v.full_name ?? "",
    born_on: v.born_on ?? "",
    gender: (v.gender ?? "female") as ApplicationSend["gender"],
    guardians,
    previous_school: optional("previous_school"),
    previous_class: optional("previous_class"),
    address: optional("address"),
    mother_tongue: optional("mother_tongue"),
    nationality: optional("nationality"),
    social_category: optional("social_category"),
  };
}
