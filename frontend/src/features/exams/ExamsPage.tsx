import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, send, type SheetSummary } from "../../api/client";
import { today } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { EmptyState, LinkButton, Loading, Notice, Page, Section, Status } from "../../components";
import { Loaded, useAcademic } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useSectionName, useStudentSchools } from "../students/data";
import { useExamData } from "./data";

export function ExamsPage() {
  const { t } = useTranslation();
  const { canAnywhere } = usePermissions();
  const found = useStudentSchools("exam.view");
  const school = found.school;
  const waiting = useExamData(
    ["corrections", school?.id, "waiting"],
    () =>
      send(
        api.GET("/schools/{school_id}/result-corrections", {
          params: { path: { school_id: school?.id ?? "" }, query: { status: "waiting" } },
        }),
      ),
    !!school && canAnywhere("result.view"),
  );
  if (found.query.isPending) return <Loading />;
  if (!school) return <NotFound />;
  const forMe = waiting.data?.items.filter((r) => r.may_decide).length ?? 0;
  const links: [string, string, boolean][] = [
    ["/exams/progress", "exams.progress.title", canAnywhere("result.view_all")],
    ["/exams/corrections", "exams.corrections.title", canAnywhere("result.view")],
    ["/exams/timetable", "exams.timetable.title", true],
    ["/exams/setup", "exams.setup.title", true],
  ];
  return (
    <Page title={t("exams.title")}>
      <SchoolChoice found={found} />
      {forMe > 0 && (
        <Notice>
          <p>{t("exams.corrections.forYou", { count: forMe })}</p>
          <LinkButton to={`/exams/corrections?school=${school.id}`}>{t("exams.corrections.open")}</LinkButton>
        </Notice>
      )}
      <div className="actions">
        {links
          .filter(([, , allowed]) => allowed)
          .map(([to, text]) => (
            <LinkButton key={to} to={`${to}?school=${school.id}`}>
              {t(text)}
            </LinkButton>
          ))}
      </div>
      {canAnywhere("mark.enter") && <OwnSheets />}
      <OwnClasses />
    </Page>
  );
}

const ORDER = { in_progress: 0, not_started: 1, submitted: 2 };

export const sheetPath = (s: SheetSummary) => `/exams/${s.exam_id}/sections/${s.section_id}/subjects/${s.class_subject_id}`;

function OwnSheets() {
  const { t } = useTranslation();
  const name = useSectionName();
  const query = useExamData(["mine"], () => send(api.GET("/my-mark-sheets")));
  return (
    <Loaded query={query}>
      {(rows) => (
        <Section title={t("exams.mySheets")}>
          {!rows.length && <EmptyState>{t("exams.noSheets")}</EmptyState>}
          <ul className="plain">
            {[...rows]
              .sort((a, b) => ORDER[a.status] - ORDER[b.status])
              .map((s) => (
                <li key={sheetPath(s)}>
                  <span>
                    <Link to={sheetPath(s)}>{t("exams.sheetOf", { subject: s.subject_name, section: name(s) })}</Link>
                    <span className="hint">{s.exam_name}</span>
                  </span>
                  <span>
                    <Status value={s.returned ? "sentBack" : s.status} />
                    <span className="hint">{t("exams.entered", { entered: s.entered, count: s.students })}</span>
                  </span>
                </li>
              ))}
          </ul>
        </Section>
      )}
    </Loaded>
  );
}

/** Sections where the person is the class teacher today. */
function OwnClasses() {
  const { t } = useTranslation();
  const name = useSectionName();
  const work = useAcademic(["mine"], () => send(api.GET("/me/teaching")));
  const own = (work.data ?? []).filter((w) => !w.subject_name && w.starts_on <= today() && (!w.ends_on || w.ends_on >= today()));
  if (!own.length) return null;
  return (
    <Section title={t("exams.myClasses")}>
      <ul className="plain">
        {own.map((w) => (
          <li key={w.section_id}>
            <span>{name(w)}</span>
            <LinkButton to={`/exams/sections/${w.section_id}`}>{t("exams.openClass")}</LinkButton>
          </li>
        ))}
      </ul>
    </Section>
  );
}
