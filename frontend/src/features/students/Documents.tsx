import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send, type Student, type StudentDocument } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, ConfirmDialog, EmptyState, Section, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { FileField } from "./FileField";
import { formOf, saveFile, STUDENTS, useRecords } from "./data";

export const useDocuments = (student_id: string, enabled = true) =>
  useRecords(
    ["documents", student_id],
    () => send(api.GET("/students/{student_id}/documents", { params: { path: { student_id } } })),
    enabled,
  );

export function Documents({ student, changes }: { student: Student; changes: boolean }) {
  const { t, i18n } = useTranslation();
  const dates = useDates();
  const [name, setName] = useState("");
  const [removing, setRemoving] = useState<StudentDocument | null>(null);
  const [round, setRound] = useState(0);
  const query = useDocuments(student.id);
  const params = { path: { student_id: student.id } };
  const add = useAction(
    (file: File) => send(api.POST("/students/{student_id}/documents", { params, ...formOf(file, { name }) })),
    {
      refresh: [STUDENTS],
      success: t("students.documents.added"),
      onDone: () => {
        setName("");
        setRound(round + 1);
      },
    },
  );
  const open = useAction(async (row: StudentDocument) => {
    const path = { document_id: row.id };
    const data = await send(api.GET("/student-documents/{document_id}/file", { params: { path }, parseAs: "blob" }));
    saveFile(data as unknown as Blob, `${row.name}.${row.media_type === "application/pdf" ? "pdf" : "jpg"}`);
  });
  const remove = useAction(
    (id: string) => send(api.DELETE("/student-documents/{document_id}", { params: { path: { document_id: id } } })),
    { refresh: [STUDENTS], success: t("students.documents.deleted"), onDone: () => setRemoving(null) },
  );
  const size = new Intl.NumberFormat(i18n.language, { maximumFractionDigits: 1 });
  const names = t("students.documents.suggestions", { returnObjects: true }) as unknown as string[];
  return (
    <Section title={t("students.documents.title")}>
      <Loaded query={query}>
        {(rows) =>
          rows.length ? (
            <ul className="plain">
              {rows.map((row) => (
                <li key={row.id}>
                  <span>
                    {row.name}
                    <span className="hint">
                      {t("students.documents.about", {
                        name: row.added_by,
                        date: dates.day(row.added_at),
                        size: size.format(row.size / 1048576),
                      })}
                    </span>
                  </span>
                  <span className="actions">
                    <Button aria-label={t("students.documents.openNamed", { name: row.name })} onPress={() => void open.run(row)}>
                      {t("students.documents.open")}
                    </Button>
                    {changes && (
                      <Button
                        kind="quiet"
                        aria-label={t("students.documents.deleteNamed", { name: row.name })}
                        onPress={() => setRemoving(row)}
                      >
                        {t("common.remove")}
                      </Button>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState>{t("students.documents.none")}</EmptyState>
          )
        }
      </Loaded>
      {changes && (
        <FileField
          key={round}
          label={t("students.documents.file")}
          hint={t("students.documents.hint")}
          accept="application/pdf,image/png,image/jpeg,image/webp"
          action={t("students.documents.add")}
          pending={add.pending}
          error={add.error}
          onUpload={(file) => void add.run(file)}
        >
          <TextField label={t("students.documents.name")} value={name} onChange={setName} isRequired maxLength={100} />
          <div className="actions">
            {names.map((n) => (
              <Button key={n} kind="quiet" aria-label={t("students.documents.useName", { name: n })} onPress={() => setName(n)}>
                {n}
              </Button>
            ))}
          </div>
        </FileField>
      )}
      {removing && (
        <ConfirmDialog
          title={t("students.documents.deleteTitle")}
          action={t("common.remove")}
          danger
          pending={remove.pending}
          error={remove.error}
          onConfirm={() => void remove.run(removing.id)}
          onClose={() => setRemoving(null)}
        >
          {t("students.documents.deleteText", { name: removing.name })}
        </ConfirmDialog>
      )}
    </Section>
  );
}
