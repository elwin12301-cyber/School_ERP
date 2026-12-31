import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type Leave, send, type Student } from "../../api/client";
import { useAction } from "../../app/actions";
import { today, useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, Dialog, Form, Section, SelectField, Status, TextField } from "../../components";
import { ATTENDANCE, type Kind, KINDS, useAttendance, useShare } from "./data";

/** On the student page, for those who may see the student's attendance. */
export function StudentAttendance({ student }: { student: Student }) {
  const { t } = useTranslation();
  const dates = useDates();
  const share = useShare();
  const { canAnywhere } = usePermissions();
  const [editing, setEditing] = useState<Leave | "new" | null>(null);
  const year = student.place?.year_id ?? "";
  const path = { student_id: student.id };
  const attendance = useAttendance(
    ["student", student.id, year],
    () => send(api.GET("/students/{student_id}/attendance", { params: { path, query: { year_id: year } } })),
    canAnywhere("attendance.view") && !!year,
  );
  const leaves = useAttendance(
    ["leaves", student.id],
    () => send(api.GET("/students/{student_id}/leaves", { params: { path } })),
    canAnywhere("attendance.view"),
  );
  // Others get the same answer as for a missing item, and so see nothing here.
  if (!leaves.data) return null;
  const changes = canAnywhere("attendance.mark") && student.status !== "former" && !student.earlier_only;
  const days = attendance.data?.days.filter((d) => d.status !== "present") ?? [];
  return (
    <Section title={t("attendance.title")}>
      {attendance.data && <p>{share(attendance.data)}</p>}
      {days.length > 0 && (
        <details>
          <summary>{t("attendance.exceptions", { count: days.length })}</summary>
          <ul className="plain">
            {days.map((d) => (
              <li key={d.on}>
                <span>
                  {dates.date(d.on)}
                  {!d.counts && <span className="hint">{t("attendance.notCounted")}</span>}
                </span>
                <span>
                  <Status value={d.status} /> {d.arrived_at}
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}
      <h3>{t("attendance.leave")}</h3>
      <ul className="plain">
        {leaves.data.map((l) => (
          <li key={l.id}>
            <span>
              {dates.range(l.first_day, l.last_day)} {l.status === "cancelled" && <Status value="cancelled" />}
              <span className="hint">
                {[t(`attendance.kinds.${l.kind}`), t("attendance.askedByNamed", { name: l.asked_by }), l.note].filter(Boolean).join(", ")}
              </span>
            </span>
            {changes && l.status === "active" && (
              <Button aria-label={t("attendance.editLeaveOf", { date: dates.range(l.first_day, l.last_day) })} onPress={() => setEditing(l)}>
                {t("common.edit")}
              </Button>
            )}
          </li>
        ))}
      </ul>
      {changes && (
        <div>
          <Button onPress={() => setEditing("new")}>{t("attendance.addLeave")}</Button>
        </div>
      )}
      {editing && <EditLeave student={student} leave={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}
    </Section>
  );
}

function EditLeave({ student, leave, onClose }: { student: Student; leave: Leave | null; onClose: () => void }) {
  const { t } = useTranslation();
  const [reason, setReason] = useState("");
  const options = { refresh: [ATTENDANCE], success: t("attendance.leaveSaved"), onDone: onClose };
  const save = useAction(async (v: Record<string, string>) => {
    const body = {
      first_day: v.first_day ?? "",
      last_day: v.last_day || (v.first_day ?? ""),
      kind: v.kind as Kind,
      asked_by: v.asked_by ?? "",
      note: v.note?.trim() || null,
      reason: reason || null,
    };
    if (leave) {
      const params = { path: { leave_id: leave.id } };
      await send(api.PATCH("/leaves/{leave_id}", { params, body: { ...body, version: leave.version } }));
    } else await send(api.POST("/students/{student_id}/leaves", { params: { path: { student_id: student.id } }, body }));
  }, options);
  const cancel = useAction(
    () =>
      send(
        api.POST("/leaves/{leave_id}/cancel", {
          params: { path: { leave_id: leave?.id ?? "" } },
          body: { version: leave?.version ?? 1, reason: reason || null },
        }),
      ),
    options,
  );
  const error = save.error ?? cancel.error;
  const [old, setOld] = useState(false);
  if (error?.code === "reason_required" && !old) setOld(true);
  const guardian = student.contacts?.guardians.find((g) => g.is_main)?.guardian.full_name;
  return (
    <Dialog title={t(leave ? "attendance.editLeave" : "attendance.addLeave")} onClose={onClose}>
      <Form error={error} onSubmit={(v) => void save.run(v)}>
        <TextField name="first_day" type="date" label={t("academics.firstDay")} defaultValue={leave?.first_day ?? today()} isRequired />
        <TextField name="last_day" type="date" label={t("academics.lastDay")} hint={t("attendance.oneDayHint")} defaultValue={leave?.last_day} />
        <SelectField
          name="kind"
          label={t("attendance.kind")}
          defaultValue={leave?.kind}
          options={KINDS.map((k) => ({ value: k, label: t(`attendance.kinds.${k}`) }))}
        />
        <TextField name="asked_by" label={t("attendance.askedBy")} defaultValue={leave?.asked_by ?? guardian} isRequired maxLength={200} />
        <TextField name="note" label={t("students.note")} hint={t("attendance.noMedical")} defaultValue={leave?.note ?? ""} minLength={3} maxLength={500} />
        {old && (
          <TextField name="reason" label={t("common.reason")} hint={t("attendance.oldLeaveHint")} value={reason} onChange={setReason} isRequired minLength={3} maxLength={500} />
        )}
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("attendance.saveLeave")}
          </Button>
          {leave && (
            <Button kind="quiet" isPending={cancel.pending} onPress={() => void cancel.run()}>
              {t("attendance.cancelLeave")}
            </Button>
          )}
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
