import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router";

import { api, type Place, send, type StudentSummary } from "../../api/client";
import { can, canAnywhere } from "../../app/permissions";
import { useMe } from "../../app/session";
import { SelectField } from "../../components";
import { useAcademic, usualYear, useSections, useYears } from "../academics/data";
import { useSchools } from "../schools/useSchools";

/** Every student query starts with this key, so any change refreshes all of them together. */
export const STUDENTS = "students";

export function useRecords<T>(key: unknown[], load: () => Promise<T>, enabled = true) {
  return useQuery({ queryKey: [STUDENTS, ...key], queryFn: load, enabled });
}

export const useStudent = (student_id: string) =>
  useRecords(["one", student_id], () => send(api.GET("/students/{student_id}", { params: { path: { student_id } } })));

/** Schools where the person holds a permission, and the one chosen in the address. */
export function useStudentSchools(code: string) {
  const me = useMe();
  const [params, setParams] = useSearchParams();
  const query = useSchools();
  const schools = (query.data ?? []).filter((s) =>
    canAnywhere({ ...me, permissions: me.permissions.filter((p) => !p.school_id || p.school_id === s.id) }, code),
  );
  const school = schools.find((s) => s.id === params.get("school")) ?? schools[0];
  const campuses = (school?.campuses ?? []).filter(
    (c) => c.status === "active" && can(me, code, school?.id, c.id),
  );
  const choose = (id: string) => setParams({ school: id });
  return { query, schools, school, campuses, choose };
}

/** Shown only to people who work with several schools. */
export function SchoolChoice({ found }: { found: ReturnType<typeof useStudentSchools> }) {
  const { t } = useTranslation();
  if (found.schools.length < 2) return null;
  return (
    <SelectField
      label={t("students.school")}
      value={found.school?.id}
      onChange={(e) => found.choose(e.target.value)}
      options={found.schools.map((s) => ({ value: s.id, label: s.name }))}
    />
  );
}

export function useSectionName() {
  const { t } = useTranslation();
  return (item: { class_name: string; section_name: string | null }) =>
    item.section_name
      ? t("academics.classAndSection", { name: item.class_name, section: item.section_name })
      : item.class_name;
}

export function usePlaceText() {
  const name = useSectionName();
  const { t } = useTranslation();
  return (place: Place | null) => (place ? name(place) : t("students.noPlace"));
}

/** Decorative: the name always stands beside it. */
export function Photo({ student, large }: { student: Pick<StudentSummary, "id" | "photo" | "full_name">; large?: boolean }) {
  const className = `photo${large ? " large" : ""}`;
  if (!student.photo) {
    return (
      <span className={className} aria-hidden>
        {[...student.full_name][0]}
      </span>
    );
  }
  return <img className={className} src={`/api/v1/students/${student.id}/photo?v=${student.photo}`} alt="" loading="lazy" />;
}

/** Month and day, without the year. */
export function useBirthday() {
  const { i18n } = useTranslation();
  const format = new Intl.DateTimeFormat(`${i18n.language}-IN`, { day: "numeric", month: "long", timeZone: "UTC" });
  return (value: string) => format.format(new Date(`2000-${value}`));
}

export const RELATIONS = ["mother", "father", "grandparent", "sibling", "relative", "legal_guardian", "other"] as const;
export const GENDERS = ["female", "male", "other", "not_stated"] as const;
export type Relation = (typeof RELATIONS)[number];
export type Gender = (typeof GENDERS)[number];

export function RelationField({ name, defaultValue }: { name: string; defaultValue?: Relation }) {
  const { t } = useTranslation();
  return (
    <SelectField
      name={name}
      label={t("students.relationship")}
      defaultValue={defaultValue ?? "mother"}
      options={RELATIONS.map((r) => ({ value: r, label: t(`students.relations.${r}`) }))}
    />
  );
}

/** Years of a school whose places may still change. */
export function useOpenYears(schoolId: string | undefined) {
  const years = useYears(schoolId);
  return { ...years, data: years.data?.filter((y) => y.status !== "closed") };
}

type SectionChoiceProps = {
  schoolId: string;
  yearId?: string;
  campusId?: string;
  without?: string;
  required?: boolean;
  name?: string;
};

/** Chooses a section by class. Without `yearId`, the year is the usual one. */
export function SectionChoice({ schoolId, yearId, campusId, without, required, name = "section_id" }: SectionChoiceProps) {
  const { t } = useTranslation();
  const sectionName = useSectionName();
  const years = useOpenYears(schoolId);
  const [chosen, setChosen] = useState("");
  const year = yearId ?? (chosen || (years.data ? usualYear(years.data)?.id : undefined));
  const sections = useSections(year ?? "");
  const usable = (year ? (sections.data ?? []) : []).filter(
    (s) => s.status === "active" && s.id !== without && (!campusId || s.campus_id === campusId),
  );
  return (
    <>
      {!yearId && (years.data?.length ?? 0) > 1 && (
        <SelectField
          label={t("academics.year")}
          value={year}
          onChange={(e) => setChosen(e.target.value)}
          options={(years.data ?? []).map((y) => ({ value: y.id, label: y.name }))}
        />
      )}
      <SelectField
        name={name}
        label={t("students.classAndSection")}
        required={required}
        defaultValue=""
        options={[
          { value: "", label: t(required ? "students.chooseSection" : "students.placeLater") },
          ...usable.map((s) => ({ value: s.id, label: sectionName({ class_name: s.class_name, section_name: s.name }) })),
        ]}
      />
    </>
  );
}

export const useStudentSettings = (school_id: string | undefined, enabled = true) =>
  useRecords(
    ["settings", school_id],
    () => send(api.GET("/schools/{school_id}/student-settings", { params: { path: { school_id: school_id ?? "" } } })),
    enabled && school_id !== undefined,
  );

export const useHouses = (school_id: string | undefined) =>
  useRecords(
    ["houses", school_id],
    () => send(api.GET("/schools/{school_id}/houses", { params: { path: { school_id: school_id ?? "" } } })),
    school_id !== undefined,
  );

export const useSection = (section_id: string) =>
  useAcademic(["section", section_id], () =>
    send(api.GET("/sections/{section_id}", { params: { path: { section_id } } })),
  );

export function formOf(file: File, values: Record<string, string> = {}) {
  const form = new FormData();
  form.append("file", file);
  for (const [key, value] of Object.entries(values)) form.append(key, value);
  return { body: form as never, bodySerializer: () => form };
}

/** Gives the browser a file to save. */
export function saveFile(data: Blob, name: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(data);
  link.download = name;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}
