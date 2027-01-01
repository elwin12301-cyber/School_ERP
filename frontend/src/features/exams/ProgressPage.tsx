import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";

import { api, type Exam, send } from "../../api/client";
import { today, useDates } from "../../app/dates";
import { CheckField, EmptyState, LinkButton, Loading, Page, Section, SelectField, Status } from "../../components";
import { Loaded, usualYear, useYears } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useSectionName, useStudentSchools } from "../students/data";
import { useExamData, useExams } from "./data";
import { sheetPath } from "./ExamsPage";

/** The exam that is running or was last. */
export const usualExam = (exams: Exam[]) =>
  [...exams].filter((e) => e.starts_on <= today()).sort((a, b) => b.starts_on.localeCompare(a.starts_on))[0] ?? exams[0];

/** Year and exam, chosen in the address so that a link leads to the same place. */
export function useExamChoice(schoolId: string | undefined) {
  const [params, setParams] = useSearchParams();
  const years = useYears(schoolId);
  const year = years.data?.find((y) => y.id === params.get("year")) ?? (years.data ? usualYear(years.data) : undefined);
  const exams = useExams(year?.id);
  const exam = exams.data?.find((e) => e.id === params.get("exam")) ?? (exams.data ? usualExam(exams.data) : undefined);
  const choose = (change: Record<string, string>) => setParams({ ...Object.fromEntries(params), ...change });
  return { years, year, exams, exam, choose };
}

export function ExamChoice({ chosen }: { chosen: ReturnType<typeof useExamChoice> }) {
  const { t } = useTranslation();
  return (
    <>
      {(chosen.years.data?.length ?? 0) > 1 && (
        <SelectField
          label={t("academics.year")}
          value={chosen.year?.id}
          onChange={(e) => chosen.choose({ year: e.target.value, exam: "" })}
          options={(chosen.years.data ?? []).map((y) => ({ value: y.id, label: y.name }))}
        />
      )}
      {!!chosen.exams.data?.length && (
        <SelectField
          label={t("exams.exam")}
          value={chosen.exam?.id}
          onChange={(e) => chosen.choose({ exam: e.target.value })}
          options={chosen.exams.data.map((e) => ({ value: e.id, label: e.name }))}
        />
      )}
    </>
  );
}

export function ProgressPage() {
  const { t } = useTranslation();
  const found = useStudentSchools("result.view_all");
  const chosen = useExamChoice(found.school?.id);
  const [campus, setCampus] = useState("");
  const place = found.campuses.find((c) => c.id === campus) ?? found.campuses[0];
  if (found.query.isPending || chosen.years.isPending) return <Loading />;
  if (!found.school || !place) return <NotFound />;
  return (
    <Page title={t("exams.progress.title")} actions={<LinkButton to="/exams">{t("exams.back")}</LinkButton>}>
      <div className="filters">
        <SchoolChoice found={found} />
        {found.campuses.length > 1 && (
          <SelectField
            label={t("academics.campus")}
            value={place.id}
            onChange={(e) => setCampus(e.target.value)}
            options={found.campuses.map((c) => ({ value: c.id, label: c.name }))}
          />
        )}
        <ExamChoice chosen={chosen} />
      </div>
      {chosen.exam ? <Progress campusId={place.id} examId={chosen.exam.id} /> : chosen.exams.isPending && chosen.year ? <Loading /> : <EmptyState>{t("exams.noExams")}</EmptyState>}
    </Page>
  );
}

function Progress({ campusId, examId }: { campusId: string; examId: string }) {
  const { t } = useTranslation();
  const dates = useDates();
  const name = useSectionName();
  const [open, setOpen] = useState(false);
  const params = { path: { campus_id: campusId }, query: { exam_id: examId } };
  const query = useExamData(["progress", campusId, examId], () => send(api.GET("/campuses/{campus_id}/exam-progress", { params })));
  return (
    <Loaded query={query}>
      {({ sections, sheets }) => {
        if (!sections.length) return <EmptyState>{t("exams.progress.none")}</EmptyState>;
        const shown = open ? sheets.filter((s) => s.status !== "submitted") : sheets;
        return (
          <>
            <Section title={t("exams.progress.sections")}>
              <ul className="plain">
                {sections.map((s) => (
                  <li key={s.section_id}>
                    <span>
                      <Link to={`/exams/sections/${s.section_id}`}>{name(s)}</Link>{" "}
                      <Status value={s.published_at ? "published" : s.submitted === s.required ? "readyToCheck" : "waiting"} />
                      {s.published_at && <span className="hint">{dates.long(s.published_at)}</span>}
                    </span>
                    <span>{t("exams.progress.submitted", { submitted: s.submitted, count: s.required })}</span>
                  </li>
                ))}
              </ul>
            </Section>
            <Section title={t("exams.progress.sheets")}>
              <CheckField label={t("exams.progress.onlyOpen")} isSelected={open} onChange={setOpen} />
              {!shown.length && <EmptyState>{t("exams.progress.allIn")}</EmptyState>}
              <ul className="plain">
                {shown.map((s) => (
                  <li key={sheetPath(s)}>
                    <span>
                      <Link to={sheetPath(s)}>{t("exams.sheetOf", { subject: s.subject_name, section: name(s) })}</Link>
                      <span className="hint">{s.teacher ?? t("exams.noTeacher")}</span>
                    </span>
                    <span>
                      <Status value={s.returned ? "sentBack" : s.status} />
                      <span className="hint">{t("exams.entered", { entered: s.entered, count: s.students })}</span>
                    </span>
                  </li>
                ))}
              </ul>
            </Section>
          </>
        );
      }}
    </Loaded>
  );
}
