import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";

import { type AcademicYear, api, type School, send, type YearProgress } from "../../api/client";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  Details,
  EmptyState,
  LinkButton,
  Notice,
  Page,
  Section,
  SelectField,
  Status,
} from "../../components";
import { useSchools } from "../schools/useSchools";
import {
  Loaded,
  useAcademic,
  useChosenSchool,
  useClassName,
  usualYear,
  useYearClasses,
  useYears,
} from "./data";
import { YearForm } from "./YearForm";

export function SetupPage() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const { query, schools, school } = useChosenSchool();
  return (
    <Page title={t("academics.title")}>
      <Loaded query={query}>
        {() =>
          school ? (
            <>
              {schools.length > 1 && (
                <div className="form">
                  <SelectField
                    label={t("academics.school")}
                    value={school.id}
                    onChange={(e) => setParams({ school: e.target.value })}
                    options={schools.map((s) => ({ value: s.id, label: s.name }))}
                  />
                </div>
              )}
              <SchoolSetup
                key={school.id}
                school={school}
                yearId={params.get("year")}
                onYear={(year) => setParams({ school: school.id, year })}
              />
            </>
          ) : (
            <EmptyState>{t("schools.none")}</EmptyState>
          )
        }
      </Loaded>
    </Page>
  );
}

type SchoolProps = { school: School; yearId: string | null; onYear: (id: string) => void };

function SchoolSetup({ school, yearId, onYear }: SchoolProps) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const years = useYears(school.id);
  const [adding, setAdding] = useState(false);
  const manages = can("academic.manage", school.id) && school.status === "active";
  return (
    <Loaded query={years}>
      {(list) => {
        const year = list.find((y) => y.id === yearId) ?? usualYear(list);
        const add = manages && (
          <Button kind={list.length ? "secondary" : "primary"} onPress={() => setAdding(true)}>
            {t("academics.addYear")}
          </Button>
        );
        return (
          <>
            {year ? (
              <>
                {list.length > 1 && (
                  <div className="form">
                    <SelectField
                      label={t("academics.year")}
                      value={year.id}
                      onChange={(e) => onYear(e.target.value)}
                      options={list.map((y) => ({
                        value: y.id,
                        label: t("academics.yearWithStatus", { name: y.name, status: t(`status.${y.status}`) }),
                      }))}
                    />
                  </div>
                )}
                <YearSummary
                  year={year}
                  more={
                    manages && (
                      <>
                        <LinkButton to={`/academics/years/${year.id}/copy`}>{t("academics.copy.title")}</LinkButton>
                        {add}
                      </>
                    )
                  }
                />
                <Progress year={year} manages={manages} />
                <YearClasses year={year} manages={manages} />
              </>
            ) : (
              <EmptyState action={add}>{t(manages ? "academics.noYears" : "academics.notSetUp")}</EmptyState>
            )}
            {adding && (
              <YearForm
                schoolId={school.id}
                onClose={(saved) => {
                  setAdding(false);
                  if (saved) onYear(saved.id);
                }}
              />
            )}
          </>
        );
      }}
    </Loaded>
  );
}

function YearSummary({ year, more }: { year: AcademicYear; more: React.ReactNode }) {
  const { t } = useTranslation();
  const dates = useDates();
  const term = year.terms.find((x) => x.id === year.current_term_id);
  return (
    <Section title={year.name}>
      {year.status === "current" && year.ended && (
        <Notice>
          <p>{t("academics.ended", { date: dates.date(year.ends_on) })}</p>
        </Notice>
      )}
      <Details
        items={[
          [t("users.status"), <Status value={year.status} />],
          [t("academics.dates"), dates.range(year.starts_on, year.ends_on)],
          [t("academics.term"), term ? term.name : t("academics.noTerm")],
        ]}
      />
      <div className="actions">
        <LinkButton to={`/academics/years/${year.id}`}>{t("academics.openYear")}</LinkButton>
        {more}
      </div>
    </Section>
  );
}

function YearClasses({ year, manages }: { year: AcademicYear; manages: boolean }) {
  const { t } = useTranslation();
  const classes = useYearClasses(year.id);
  const nameOf = useClassName(classes.data ?? []);
  return (
    <div id="classes">
      <Section title={t("academics.classesInYear", { year: year.name })}>
        <Loaded query={classes}>
          {(list) =>
            list.length ? (
              <ul className="plain">
                {list.map((c) => (
                  <li key={c.class_id}>
                    <Link to={`/academics/years/${year.id}/classes/${c.class_id}`}>{nameOf(c)}</Link>
                    <span className="hint">
                      {t("academics.sectionCount", { count: c.section_count })},{" "}
                      {t("academics.subjectCount", { count: c.subjects.length })}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState>{t("academics.noClasses")}</EmptyState>
            )
          }
        </Loaded>
        {manages && (
          <div className="actions">
            <LinkButton to={`/academics/schools/${year.school_id}/classes`}>{t("academics.manageClasses")}</LinkButton>
            <LinkButton to={`/academics/schools/${year.school_id}/subjects`}>{t("academics.manageSubjects")}</LinkButton>
          </div>
        )}
      </Section>
    </div>
  );
}

type Gap = YearProgress["sections_needing_teachers"][number];

function Missing({ year, gaps }: { year: AcademicYear; gaps: Gap[] }) {
  const { t } = useTranslation();
  const [all, setAll] = useState(false);
  const campuses = useSchools().data?.find((s) => s.id === year.school_id)?.campuses ?? [];
  const nameOf = useClassName(gaps.map((g) => ({ name: g.class_name, board_name: g.board_name })));
  const shown = all ? gaps : gaps.slice(0, 10);
  return (
    <div id="teachers">
      <Section title={t("academics.needTeachers")}>
        <ul className="plain">
          {shown.map((g) => {
            const name = nameOf({ name: g.class_name, board_name: g.board_name });
            return (
              <li key={g.section_id}>
                <span>
                  <Link to={`/academics/sections/${g.section_id}`}>
                    {g.section_name ? t("academics.classAndSection", { name, section: g.section_name }) : name}
                  </Link>
                  {campuses.length > 1 && (
                    <span className="hint">{campuses.find((c) => c.id === g.campus_id)?.name}</span>
                  )}
                </span>
                <span className="hint">
                  {[
                    g.needs_class_teacher && t("academics.classTeacher"),
                    g.subjects_without_teacher > 0 &&
                      t("academics.subjectCount", { count: g.subjects_without_teacher }),
                  ]
                    .filter(Boolean)
                    .join(", ")}
                </span>
              </li>
            );
          })}
        </ul>
        {!all && gaps.length > shown.length && (
          <div>
            <Button onPress={() => setAll(true)}>{t("academics.showAll", { count: gaps.length })}</Button>
          </div>
        )}
      </Section>
    </div>
  );
}

/** What is still missing, in the order that works best. */
function Progress({ year, manages }: { year: AcademicYear; manages: boolean }) {
  const { t } = useTranslation();
  const progress = useAcademic(["progress", year.id], () =>
    send(api.GET("/academic-years/{year_id}/progress", { params: { path: { year_id: year.id } } })),
  );
  const classes = `/academics/schools/${year.school_id}/classes`;
  return (
    <Loaded query={progress}>
      {(p) => {
        if (year.status === "closed") return null;
        const steps: [string, boolean, string][] = [
          [t("academics.steps.boards"), p.boards > 0, classes],
          [t("academics.steps.classes"), p.classes > 0, classes],
          [t("academics.steps.sections"), p.classes > 0 && !p.classes_without_sections, "#classes"],
          [
            t("academics.steps.subjects"),
            p.classes > p.classes_without_subjects,
            p.subjects ? "#classes" : `/academics/schools/${year.school_id}/subjects`,
          ],
          ...(p.sections_without_class_teacher === null
            ? []
            : ([
                [t("academics.steps.teachers"), p.sections > 0 && !p.sections_needing_teachers.length, p.sections ? "#teachers" : "#classes"],
              ] as [string, boolean, string][])),
          [t("academics.steps.current"), year.status !== "planned", `/academics/years/${year.id}`],
        ];
        const left = steps.filter(([, done]) => !done).length;
        return (
          <>
            {manages && (
              <Section title={t("academics.steps.title")}>
                <p>{left ? t("academics.steps.left", { count: left }) : t("academics.steps.done")}</p>
                <ul className="plain">
                  {steps.map(([text, done, to]) => (
                    <li key={text}>
                      {to.startsWith("#") ? <a href={to}>{text}</a> : <Link to={to}>{text}</Link>}
                      <Status value={done ? "done" : "todo"} />
                    </li>
                  ))}
                </ul>
              </Section>
            )}
            {p.sections_needing_teachers.length > 0 && <Missing year={year} gaps={p.sections_needing_teachers} />}
          </>
        );
      }}
    </Loaded>
  );
}
