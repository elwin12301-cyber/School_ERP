import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send, type Student } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, Details, Form, Section, TextField } from "../../components";
import { Loaded, useSeenVersion } from "../academics/data";
import { optional } from "./StudentForm";
import { STUDENTS, useRecords } from "./data";

const REPORTING = ["pen", "apaar_id", "social_category"] as const;

/** Loaded only when someone opens it, because each viewing is recorded. */
export function RestrictedDetails({ student, changes }: { student: Student; changes: boolean }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  return (
    <Section title={t("students.restricted.title")}>
      {open ? (
        <Opened student={student} changes={changes} />
      ) : (
        <>
          <p>{t("students.restricted.text")}</p>
          <div>
            <Button onPress={() => setOpen(true)}>{t("students.restricted.open")}</Button>
          </div>
        </>
      )}
    </Section>
  );
}

function Opened({ student, changes }: { student: Student; changes: boolean }) {
  const { t } = useTranslation();
  const params = { path: { student_id: student.id } };
  const [editing, setEditing] = useState(false);
  const query = useRecords(["restricted", student.id], () =>
    send(api.GET("/students/{student_id}/restricted", { params })),
  );
  const save = useAction(
    (v: Record<string, string>, offered: string[], version: number) =>
      send(
        api.PUT("/students/{student_id}/restricted", {
          params,
          body: {
            version,
            contact_note: optional(v.contact_note),
            ...Object.fromEntries(offered.map((name) => [name, optional(v[name])])),
          },
        }),
      ),
    { refresh: [STUDENTS], success: t("students.saved"), onDone: () => setEditing(false) },
  );
  const version = useSeenVersion(query.data?.version ?? 0, save.error);
  return (
    <Loaded query={query}>
      {(found) =>
        editing ? (
          <Form error={save.error} onSubmit={(v) => void save.run(v, found.offered, version || found.version)}>
            <TextField
              name="contact_note"
              label={t("students.restricted.contact_note")}
              hint={t("students.restricted.noteHint")}
              defaultValue={found.contact_note ?? ""}
              maxLength={1000}
              autoFocus
            />
            {REPORTING.filter((name) => found.offered.includes(name)).map((name) => (
              <TextField
                key={name}
                name={name}
                label={t(`students.restricted.${name}`)}
                defaultValue={found[name] ?? ""}
                maxLength={name === "social_category" ? 50 : 20}
              />
            ))}
            <div className="actions">
              <Button type="submit" kind="primary" isPending={save.pending}>
                {t("students.restricted.save")}
              </Button>
              <Button onPress={() => setEditing(false)}>{t("common.cancel")}</Button>
            </div>
          </Form>
        ) : (
          <>
            <Details
              items={(["contact_note", ...REPORTING.filter((name) => found.offered.includes(name))] as const).map((name) => [
                t(`students.restricted.${name}`),
                found[name] ?? t("students.notRecorded"),
              ])}
            />
            {changes && (
              <div>
                <Button onPress={() => setEditing(true)}>{t("students.restricted.edit")}</Button>
              </div>
            )}
          </>
        )
      }
    </Loaded>
  );
}
