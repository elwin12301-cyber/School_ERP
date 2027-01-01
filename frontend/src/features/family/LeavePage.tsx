import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type FamilyChild, type FamilyLeave, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { today, useDates } from "../../app/dates";
import { Button, EmptyState, Form, Notice, Section, SelectField, Status, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { type Kind, KINDS, shift } from "../attendance/data";
import { useOnce } from "../fees/data";
import { ChildPage, FAMILY, useFamilyData, WithChild } from "./data";

/** Asking for leave. The school decides, and its answer appears here (Story 6). */
export function LeavePage() {
  return <WithChild>{(child) => <Leave key={child.student_id} child={child} />}</WithChild>;
}

function Leave({ child }: { child: FamilyChild }) {
  const { t } = useTranslation();
  const [asked, setAsked] = useState(0);
  const query = useFamilyData(["leave", child.student_id], () =>
    send(api.GET("/family/children/{student_id}/leave-requests", { params: { path: { student_id: child.student_id } } })),
  );
  return (
    <ChildPage child={child} title={t("family.leave.title")}>
      <Section title={t("family.leave.ask")}>
        {/* A new form, with a new key, after each request. */}
        <Ask key={asked} child={child} onDone={() => setAsked(asked + 1)} />
      </Section>
      <Section title={t("family.leave.earlier")}>
        <Loaded query={query}>
          {(rows) =>
            rows.length ? (
              <ul className="plain">
                {rows.map((r) => (
                  <Request key={r.id} child={child} row={r} />
                ))}
              </ul>
            ) : (
              <EmptyState>{t("family.leave.none")}</EmptyState>
            )
          }
        </Loaded>
      </Section>
    </ChildPage>
  );
}

function Ask({ child, onDone }: { child: FamilyChild; onDone: () => void }) {
  const { t } = useTranslation();
  const once = useOnce();
  const ask = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/family/children/{student_id}/leave-requests", {
          params: { path: { student_id: child.student_id }, ...once },
          body: {
            first_day: v.first_day ?? "",
            last_day: v.last_day || (v.first_day ?? ""),
            kind: v.kind as Kind,
            note: v.note?.trim() || null,
          },
        }),
      ),
    { refresh: [FAMILY], success: t("family.leave.sent"), onDone },
  );
  return (
    <Form error={ask.error} onSubmit={(v) => void ask.run(v)}>
      <TextField name="first_day" type="date" label={t("academics.firstDay")} defaultValue={shift(today(), 1)} isRequired />
      <TextField name="last_day" type="date" label={t("academics.lastDay")} hint={t("attendance.oneDayHint")} />
      <SelectField name="kind" label={t("attendance.kind")} options={KINDS.map((k) => ({ value: k, label: t(`attendance.kinds.${k}`) }))} />
      <TextField name="note" label={t("students.note")} hint={t("attendance.noMedical")} maxLength={500} />
      <div className="actions">
        <Button type="submit" kind="primary" isPending={ask.pending}>
          {t("family.leave.send")}
        </Button>
      </div>
    </Form>
  );
}

function Request({ child, row }: { child: FamilyChild; row: FamilyLeave }) {
  const { t } = useTranslation();
  const dates = useDates();
  const days = row.first_day === row.last_day ? dates.date(row.first_day) : dates.range(row.first_day, row.last_day);
  const withdraw = useAction(
    () =>
      send(
        api.POST("/family/children/{student_id}/leave-requests/{leave_request_id}/withdraw", {
          params: { path: { student_id: child.student_id, leave_request_id: row.id } },
        }),
      ),
    { refresh: [FAMILY], success: t("family.leave.withdrawn") },
  );
  return (
    <li>
      <span>
        <strong>{days}</strong>
        <span className="hint">{[t(`attendance.kinds.${row.kind}`), row.note, !row.asked_by_me && t("family.leave.byOther")].filter(Boolean).join(", ")}</span>
        {row.answer && <span>{t("family.leave.answer", { text: row.answer })}</span>}
      </span>
      <span className="actions">
        <Status value={row.status} />
        {row.status === "waiting" && row.asked_by_me && (
          <Button kind="quiet" aria-label={t("family.leave.withdrawNamed", { days })} isPending={withdraw.pending} onPress={() => void withdraw.run()}>
            {t("family.leave.withdraw")}
          </Button>
        )}
      </span>
      {withdraw.error && <Notice kind="error">{withdraw.error.message || t("errors.server")}</Notice>}
    </li>
  );
}
