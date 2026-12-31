import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, send } from "../../api/client";
import { EmptyState, LinkButton, Loading, Notice, Page, SelectField } from "../../components";
import { Loaded, useClasses, usualYear, useYears } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useSectionName, useStudentSchools } from "../students/data";
import { useAttendance, useShare } from "./data";

export function LowAttendance() {
  const { t } = useTranslation();
  const found = useStudentSchools("attendance.view_all");
  const [campus, setCampus] = useState("");
  const [picked, setPicked] = useState<string | null>(null);
  const years = useYears(found.school?.id);
  const classes = useClasses(found.school?.id ?? "").data ?? [];
  const chosen = found.campuses.find((c) => c.id === campus) ?? found.campuses[0];
  const year = years.data ? usualYear(years.data) : undefined;
  // One class first: working through a whole campus takes longer.
  const classId = picked ?? classes[0]?.id ?? "";
  if (found.query.isPending || years.isPending) return <Loading />;
  if (!found.school || !chosen) return <NotFound />;
  return (
    <Page title={t("attendance.low")} actions={<LinkButton to="/attendance">{t("attendance.back")}</LinkButton>}>
      <div className="filters">
        <SchoolChoice found={found} />
        {found.campuses.length > 1 && (
          <SelectField
            label={t("academics.campus")}
            value={chosen.id}
            onChange={(e) => setCampus(e.target.value)}
            options={found.campuses.map((c) => ({ value: c.id, label: c.name }))}
          />
        )}
        <SelectField
          label={t("students.class")}
          value={classId}
          onChange={(e) => setPicked(e.target.value)}
          options={[...classes.map((c) => ({ value: c.id, label: c.name })), { value: "", label: t("attendance.allClasses") }]}
        />
      </div>
      {year ? <List campusId={chosen.id} yearId={year.id} classId={classId} /> : <EmptyState>{t("students.import.noYear")}</EmptyState>}
    </Page>
  );
}

function List({ campusId, yearId, classId }: { campusId: string; yearId: string; classId: string }) {
  const { t } = useTranslation();
  const name = useSectionName();
  const share = useShare();
  const query = useAttendance(["low", campusId, yearId, classId], () =>
    send(
      api.GET("/campuses/{campus_id}/low-attendance", {
        params: { path: { campus_id: campusId }, query: { year_id: yearId, ...(classId ? { class_id: classId } : {}) } },
      }),
    ),
  );
  return (
    <Loaded query={query}>
      {(found) =>
        found.limit === null ? (
          <EmptyState action={<LinkButton to="/attendance/school-days">{t("attendance.schoolDays")}</LinkButton>}>
            {t("attendance.noLimit")}
          </EmptyState>
        ) : (
          <>
            <p>{t("attendance.belowLimit", { limit: found.limit, count: found.students.length })}</p>
            <ul className="plain">
              {found.students.map((s) => (
                <li key={s.student_id}>
                  <span>
                    <Link to={`/students/${s.student_id}`}>{s.full_name}</Link>
                    <span className="hint">{name(s)}</span>
                  </span>
                  <span>{share(s)}</span>
                </li>
              ))}
            </ul>
            <Notice>{t("attendance.notEligibility")}</Notice>
          </>
        )
      }
    </Loaded>
  );
}
