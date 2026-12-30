import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";

import { type AcademicYear, api, type School, send } from "../../api/client";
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
                <YearSummary year={year} more={add} />
                {manages && year.status !== "closed" && <Steps year={year} />}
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

/** What is still missing, in the order that works best. */
function Steps({ year }: { year: AcademicYear }) {
  const { t } = useTranslation();
  const progress = useAcademic(["progress", year.id], () =>
    send(api.GET("/academic-years/{year_id}/progress", { params: { path: { year_id: year.id } } })),
  );
  const classes = `/academics/schools/${year.school_id}/classes`;
  return (
    <Loaded query={progress}>
      {(p) => {
        const steps: [string, boolean, string][] = [
          [t("academics.steps.boards"), p.boards > 0, classes],
          [t("academics.steps.classes"), p.classes > 0, classes],
          [t("academics.steps.sections"), p.classes > 0 && !p.classes_without_sections, "#classes"],
          [
            t("academics.steps.subjects"),
            p.classes > p.classes_without_subjects,
            p.subjects ? "#classes" : `/academics/schools/${year.school_id}/subjects`,
          ],
          [t("academics.steps.current"), year.status !== "planned", `/academics/years/${year.id}`],
        ];
        const left = steps.filter(([, done]) => !done).length;
        return (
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
        );
      }}
    </Loaded>
  );
}
