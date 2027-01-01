import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { type Absence, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { today, useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  Dialog,
  EmptyState,
  Form,
  LinkButton,
  Loading,
  Page,
  Section,
  SelectField,
  Status,
  TextField,
} from "../../components";
import { Loaded } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useSectionName, useStudentSchools } from "../students/data";
import { ATTENDANCE, type Kind, KINDS, STATUSES, useAttendance } from "./data";

export function TodayPage() {
  const { t } = useTranslation();
  const { canAnywhere } = usePermissions();
  const found = useStudentSchools("attendance.view");
  const [campus, setCampus] = useState("");
  const [on, setOn] = useState(today());
  const chosen = found.campuses.find((c) => c.id === campus) ?? found.campuses[0];
  if (found.query.isPending) return <Loading />;
  if (!found.school || !chosen) return <NotFound />;
  return (
    <Page
      title={t("attendance.title")}
      actions={
        <>
          {canAnywhere("attendance.mark") && <LinkButton to="/attendance/requests">{t("attendance.requests.title")}</LinkButton>}
          {canAnywhere("attendance.view_all") && <LinkButton to="/attendance/low">{t("attendance.low")}</LinkButton>}
          <LinkButton to={`/attendance/school-days?school=${found.school.id}`}>{t("attendance.schoolDays")}</LinkButton>
        </>
      }
    >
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
        <TextField type="date" label={t("attendance.date")} value={on} isRequired onChange={(day) => day && setOn(day)} />
      </div>
      <Sections campusId={chosen.id} on={on} />
      {on <= today() && <Absences campusId={chosen.id} on={on} />}
    </Page>
  );
}

function Sections({ campusId, on }: { campusId: string; on: string }) {
  const { t } = useTranslation();
  const name = useSectionName();
  const params = { path: { campus_id: campusId }, query: { on } };
  const query = useAttendance(["day", campusId, on], () => send(api.GET("/campuses/{campus_id}/attendance", { params })));
  return (
    <Loaded query={query}>
      {({ sections }) => {
        const missing = sections.filter((s) => s.day === "school_day" && !s.marked).length;
        return (
          <Section title={t("attendance.sections")}>
            {sections.length ? (
              <p role="status">{missing ? t("attendance.missing", { count: missing }) : t("attendance.allMarked")}</p>
            ) : (
              <EmptyState>{t("attendance.noSections")}</EmptyState>
            )}
            <ul className="plain">
              {[...sections]
                .sort((a, b) => Number(a.marked) - Number(b.marked))
                .map((s) => (
                  <li key={s.section_id}>
                    <span>
                      <Link to={`/attendance/sections/${s.section_id}/${on}`}>{name(s)}</Link>{" "}
                      <Status value={s.day !== "school_day" ? s.day : s.marked ? "marked" : "notMarked"} />
                      <span className="hint">{s.class_teacher ?? t("attendance.noClassTeacher")}</span>
                    </span>
                    {s.marked && (
                      <span>
                        {STATUSES.filter((x) => s.counts[x] > 0)
                          .map((x) => t("attendance.countOf", { status: t(`attendance.statuses.${x}`), count: s.counts[x] }))
                          .join(", ")}
                        {s.counts.not_marked > 0 && (
                          <span className="hint">{t("attendance.notMarked", { count: s.counts.not_marked })}</span>
                        )}
                      </span>
                    )}
                  </li>
                ))}
            </ul>
          </Section>
        );
      }}
    </Loaded>
  );
}

function Absences({ campusId, on }: { campusId: string; on: string }) {
  const { t } = useTranslation();
  const dates = useDates();
  const name = useSectionName();
  const { canAnywhere } = usePermissions();
  const [calling, setCalling] = useState<Absence | null>(null);
  const params = { path: { campus_id: campusId }, query: { on } };
  const query = useAttendance(["absences", campusId, on], () => send(api.GET("/campuses/{campus_id}/absences", { params })));
  return (
    <Loaded query={query}>
      {(rows) => (
        <Section title={t("attendance.absences")}>
          <p>{rows.length ? t("attendance.absenceCount", { count: rows.length }) : t("attendance.nobodyAbsent")}</p>
          <ul className="plain">
            {[...rows]
              .sort((a, b) => Number(a.last_result?.result === "reached") - Number(b.last_result?.result === "reached"))
              .map((a) => (
                <li key={a.student_id}>
                  <span>
                    <Link to={`/students/${a.student_id}`}>{a.full_name}</Link>{" "}
                    <Status value={a.last_result?.result ?? "toCall"} />
                    <span className="hint">{name(a)}</span>
                    {a.last_result && (
                      <span className="hint">
                        {[
                          a.last_result.kind && t(`attendance.kinds.${a.last_result.kind}`),
                          a.last_result.note,
                          a.last_result.by,
                          dates.long(a.last_result.at),
                        ]
                          .filter(Boolean)
                          .join(", ")}
                      </span>
                    )}
                  </span>
                  <span className="actions">
                    {a.main_contact && (
                      <span>
                        {a.main_contact.full_name}{" "}
                        {a.main_contact.phone && (
                          <a href={`tel:${a.main_contact.phone}`} dir="ltr">
                            {a.main_contact.phone}
                          </a>
                        )}
                      </span>
                    )}
                    {canAnywhere("attendance.mark") && (
                      <Button aria-label={t("attendance.recordFor", { name: a.full_name })} onPress={() => setCalling(a)}>
                        {t("attendance.recordCall")}
                      </Button>
                    )}
                  </span>
                </li>
              ))}
          </ul>
          {calling && <Call absence={calling} on={on} onClose={() => setCalling(null)} />}
        </Section>
      )}
    </Loaded>
  );
}

function Call({ absence, on, onClose }: { absence: Absence; on: string; onClose: () => void }) {
  const { t } = useTranslation();
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/sections/{section_id}/attendance/{on}/contacts", {
          params: { path: { section_id: absence.section_id, on } },
          body: {
            student_id: absence.student_id,
            result: v.result as "reached",
            kind: (v.kind || null) as Kind | null,
            note: v.note?.trim() || null,
          },
        }),
      ),
    { refresh: [ATTENDANCE], success: t("attendance.callSaved"), onDone: onClose },
  );
  return (
    <Dialog title={t("attendance.callTitle", { name: absence.full_name })} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <SelectField
          name="result"
          label={t("attendance.callResult")}
          options={(["reached", "not_reached", "wrong_number"] as const).map((r) => ({ value: r, label: t(`status.${r}`) }))}
        />
        <SelectField
          name="kind"
          label={t("attendance.kind")}
          options={[{ value: "", label: t("students.notRecorded") }, ...KINDS.map((k) => ({ value: k, label: t(`attendance.kinds.${k}`) }))]}
        />
        <TextField name="note" label={t("students.note")} hint={t("attendance.noMedical")} minLength={3} maxLength={500} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("attendance.saveCall")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
