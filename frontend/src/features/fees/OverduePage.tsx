import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, EmptyState, LinkButton, Loading, Page, SelectField } from "../../components";
import { Loaded, useClasses } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { saveFile, SchoolChoice, useSectionName, useStudentSchools } from "../students/data";
import { Call } from "./AccountPage";
import { useFees, useMoney } from "./data";

export function OverduePage() {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const name = useSectionName();
  const { canAnywhere } = usePermissions();
  const found = useStudentSchools("fee.view");
  const classes = useClasses(found.school?.id ?? "").data ?? [];
  const [campus, setCampus] = useState("");
  const [classId, setClassId] = useState("");
  const [calling, setCalling] = useState<string | null>(null);
  const chosen = found.campuses.find((c) => c.id === campus) ?? found.campuses[0];
  const params = { path: { campus_id: chosen?.id ?? "" }, query: classId ? { class_id: classId } : {} };
  const query = useFees(["overdue", chosen?.id, classId], () => send(api.GET("/campuses/{campus_id}/overdue-fees", { params })), !!chosen);
  const download = useAction(
    async () => {
      const data = await send(api.GET("/campuses/{campus_id}/overdue-fees/file", { params, parseAs: "blob" }));
      saveFile(data as unknown as Blob, "overdue-fees.xlsx");
    },
    { success: t("students.export.done") },
  );
  if (found.query.isPending) return <Loading />;
  if (!found.school || !chosen) return <NotFound />;
  return (
    <Page title={t("fees.overdue.title")} actions={<LinkButton to="/fees">{t("fees.back")}</LinkButton>}>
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
          onChange={(e) => setClassId(e.target.value)}
          options={[{ value: "", label: t("attendance.allClasses") }, ...classes.map((c) => ({ value: c.id, label: c.name }))]}
        />
        {canAnywhere("fee.export") && (
          <Button isPending={download.pending} onPress={() => void download.run()}>
            {t("students.export.action")}
          </Button>
        )}
      </div>
      <Loaded query={query}>
        {(list) =>
          list.students.length ? (
            <>
              <p role="status">{t("fees.overdue.total", { count: list.students.length, amount: money(list.total) })}</p>
              <ul className="plain">
                {list.students.map((s) => (
                  <li key={s.student_id}>
                    <span>
                      <Link to={`/fees/students/${s.student_id}`}>{s.full_name}</Link>
                      <span className="hint">
                        {s.class_name && `${name({ class_name: s.class_name, section_name: s.section_name })}, `}
                        {t("fees.overdue.since", { date: dates.date(s.oldest_due_on) })}
                      </span>
                      {(s.last_note ?? s.promised_on) && (
                        <span className="hint">
                          {[s.last_note, s.promised_on && t("fees.calls.promised", { date: dates.date(s.promised_on) })].filter(Boolean).join(", ")}
                        </span>
                      )}
                    </span>
                    <span className="actions">
                      <strong>{money(s.overdue)}</strong>
                      {s.main_contact?.phone && (
                        <a href={`tel:${s.main_contact.phone}`} dir="ltr">
                          {s.main_contact.phone}
                        </a>
                      )}
                      {canAnywhere("fee.collect") && (
                        <Button aria-label={t("attendance.recordFor", { name: s.full_name })} onPress={() => setCalling(s.student_id)}>
                          {t("attendance.recordCall")}
                        </Button>
                      )}
                    </span>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <EmptyState>{t("fees.overdue.none")}</EmptyState>
          )
        }
      </Loaded>
      {calling && <Call studentId={calling} onClose={() => setCalling(null)} />}
    </Page>
  );
}
