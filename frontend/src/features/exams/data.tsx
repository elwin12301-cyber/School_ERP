import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import { type AcademicYear, api, type Exam, type MarkState, type PeriodKind, type SchoolSection, send } from "../../api/client";
import { usePermissions } from "../../app/permissions";
import { Loaded, useYear } from "../academics/data";
import { useSectionOf } from "../attendance/data";
import { NotFound } from "../errors/NotFound";
import { useSchools } from "../schools/useSchools";

/** Every exam query starts with this key, so any change refreshes all of them together. */
export const EXAMS = "exams";

export function useExamData<T>(key: unknown[], load: () => Promise<T>, enabled = true) {
  return useQuery({ queryKey: [EXAMS, ...key], queryFn: load, enabled });
}

export const useExams = (year_id: string | undefined) =>
  useExamData(
    ["of", year_id],
    () => send(api.GET("/academic-years/{year_id}/exams", { params: { path: { year_id: year_id ?? "" } } })),
    year_id !== undefined,
  );

export const useScales = (school_id: string | undefined) =>
  useExamData(
    ["scales", school_id],
    () => send(api.GET("/schools/{school_id}/grading-scales", { params: { path: { school_id: school_id ?? "" } } })),
    school_id !== undefined,
  );

export const useAreas = (school_id: string | undefined) =>
  useExamData(
    ["areas", school_id],
    () => send(api.GET("/schools/{school_id}/co-scholastic-areas", { params: { path: { school_id: school_id ?? "" } } })),
    school_id !== undefined,
  );

/** Marks are whole hundredths everywhere. Only here do they become 45.5. */
export function toMark(text: string): number | null {
  const found = /^(\d{1,4})(?:\.(\d{1,2}))?$/.exec(text.trim());
  return found ? Number(found[1]) * 100 + Number((found[2] ?? "").padEnd(2, "0")) : null;
}

export const inMarks = (value: number | null | undefined) =>
  value === null || value === undefined ? "" : String(value / 100);

/** A mark as people read it: a number, or that the student was absent or exempt. */
export function useMarkText() {
  const { t } = useTranslation();
  return (state: MarkState | "missing", value: number | null | undefined) =>
    state === "mark" ? inMarks(value) : state === "empty" || state === "missing" ? "" : t(`exams.states.${state}`);
}

/** What the person may do in one section. The server decides again. */
export function useSectionRights(section: SchoolSection) {
  const { can } = usePermissions();
  const schools = useSchools().data ?? [];
  const school = schools.find((s) => s.campuses.some((c) => c.id === section.campus_id))?.id;
  return (code: string) => can(code, school, section.campus_id);
}

export type Period = { kind: PeriodKind; id: string; name: string };

/** Everything that can have a result: each exam, each term with exams, and the year. */
export function periodsOf(year: AcademicYear, exams: Exam[]): Period[] {
  return [
    ...exams.map((e) => ({ kind: "exam" as const, id: e.id, name: e.name })),
    ...year.terms
      .filter((term) => exams.some((e) => e.term_id === term.id))
      .map((term) => ({ kind: "term" as const, id: term.id, name: term.name })),
    ...(exams.length ? [{ kind: "year" as const, id: year.id, name: year.name }] : []),
  ];
}

type InSection = { section: SchoolSection; year: AcademicYear; periods: Period[] };

/** Loads what every page about one section needs. */
export function WithSection({ id, children }: { id: string; children: (found: InSection) => ReactNode }) {
  const section = useSectionOf(id);
  return <Loaded query={section}>{(found) => <WithYear section={found}>{children}</WithYear>}</Loaded>;
}

function WithYear({ section, children }: { section: SchoolSection; children: (found: InSection) => ReactNode }) {
  const year = useYear(section.year_id);
  const exams = useExams(section.year_id);
  return (
    <Loaded query={year}>
      {(y) => <Loaded query={exams}>{(list) => children({ section, year: y, periods: periodsOf(y, list) })}</Loaded>}
    </Loaded>
  );
}

/** The same, for a page about one exam, term or year in the address. */
export function WithPeriod({ children }: { children: (found: InSection & { period: Period }) => ReactNode }) {
  const { id = "", kind, period: periodId } = useParams();
  return (
    <WithSection id={id}>
      {(found) => {
        const period = found.periods.find((p) => p.kind === kind && p.id === periodId);
        return period ? children({ ...found, period }) : <NotFound />;
      }}
    </WithSection>
  );
}

export const useSectionLabel = () => {
  const { t } = useTranslation();
  return (section: SchoolSection) =>
    section.name ? t("academics.classAndSection", { name: section.class_name, section: section.name }) : section.class_name;
};

export const usePercent = () => {
  const { t } = useTranslation();
  return (value: number | null) => (value === null ? "–" : t("exams.percent", { value }));
};
