import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send, type Student } from "../../api/client";
import { useAction } from "../../app/actions";
import { today, useDates } from "../../app/dates";
import { Button, Dialog, Form, Section, SelectField, Status, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { STUDENTS, useRecords } from "./data";

const METHODS = ["paper", "in_person", "email", "phone"] as const;

export function Consents({ student, changes }: { student: Student; changes: boolean }) {
  const { t } = useTranslation();
  const dates = useDates();
  const [recording, setRecording] = useState<{ id: string | null; name: string } | null>(null);
  const path = { student_id: student.id };
  const query = useRecords(["consents", student.id], () =>
    send(api.GET("/students/{student_id}/consents", { params: { path } })),
  );
  const guardians = student.contacts?.guardians ?? [];
  return (
    <Section title={t("students.consents.title")}>
      <Loaded query={query}>
        {(found) => (
          <>
            <ul className="plain">
              {found.present.map((item) => {
                const name = item.name ?? t("students.consents.notice");
                return (
                  <li key={item.purpose_id ?? "notice"}>
                    <span>
                      {name} <Status value={item.state ?? "notRecorded"} />
                    </span>
                    {changes && guardians.length > 0 && (
                      <Button
                        aria-label={t("students.consents.recordNamed", { name })}
                        onPress={() => setRecording({ id: item.purpose_id, name })}
                      >
                        {t("students.consents.record")}
                      </Button>
                    )}
                  </li>
                );
              })}
            </ul>
            {found.history.length > 0 && (
              <details>
                <summary>{t("students.consents.history")}</summary>
                <ul className="plain">
                  {found.history.map((row) => (
                    <li key={row.id}>
                      <span>
                        {row.purpose_name ?? t("students.consents.notice")} <Status value={row.state} />
                        <span className="hint">
                          {t("students.consents.by", {
                            name: row.guardian_name,
                            method: t(`students.consents.methods.${row.method}`),
                          })}
                        </span>
                      </span>
                      <span>{dates.date(row.on)}</span>
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </>
        )}
      </Loaded>
      {recording && (
        <Record student={student} purpose={recording} onClose={() => setRecording(null)} />
      )}
    </Section>
  );
}

type RecordProps = { student: Student; purpose: { id: string | null; name: string }; onClose: () => void };

function Record({ student, purpose, onClose }: RecordProps) {
  const { t } = useTranslation();
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/students/{student_id}/consents", {
          params: { path: { student_id: student.id } },
          body: {
            purpose_id: purpose.id,
            guardian_id: v.guardian_id ?? "",
            state: purpose.id ? (v.state as "given") : "received",
            on: v.on ?? "",
            method: v.method as (typeof METHODS)[number],
          },
        }),
      ),
    { refresh: [STUDENTS], success: t("students.saved"), onDone: onClose },
  );
  return (
    <Dialog title={purpose.name} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        {purpose.id && (
          <SelectField
            name="state"
            label={t("students.consents.answer")}
            options={(["given", "withdrawn"] as const).map((s) => ({ value: s, label: t(`status.${s}`) }))}
          />
        )}
        <SelectField
          name="guardian_id"
          label={t("students.consents.guardian")}
          options={(student.contacts?.guardians ?? []).map((g) => ({ value: g.guardian.id, label: g.guardian.full_name }))}
        />
        <TextField name="on" type="date" label={t("students.consents.on")} defaultValue={today()} isRequired />
        <SelectField
          name="method"
          label={t("students.consents.method")}
          options={METHODS.map((m) => ({ value: m, label: t(`students.consents.methods.${m}`) }))}
        />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("students.consents.save")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
