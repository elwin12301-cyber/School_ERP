import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type StaffDocument, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, Form, Section, SelectField, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { formOf, saveFile } from "../students/data";
import { DOCUMENT_KINDS, HR, useHrData } from "./data";

/** Documents of one person. Without an id they are the signed-in person's own, to read only. */
export function Documents({ staffId }: { staffId?: string }) {
  const { t } = useTranslation();
  const dates = useDates();
  const list = useHrData(["documents", staffId ?? "mine"], () =>
    staffId
      ? send(api.GET("/hr/staff/{staff_id}/documents", { params: { path: { staff_id: staffId } } }))
      : send(api.GET("/me/staff/documents")),
  );
  const open = useAction(async (row: StaffDocument) => {
    const path = { params: { path: { document_id: row.id } }, parseAs: "blob" as const };
    const data = staffId
      ? await send(api.GET("/hr/documents/{document_id}", path))
      : await send(api.GET("/me/staff/documents/{document_id}", path));
    const extension = row.media_type === "application/pdf" ? "pdf" : "jpg";
    saveFile(data as unknown as Blob, `${row.kind}.${extension}`);
  });
  return (
    <Section title={t("staffing.documents.title")}>
      <Loaded query={list}>
        {(found) =>
          found.items.length === 0 ? (
            <p>{t("staffing.documents.none")}</p>
          ) : (
            <ul className="plain">
              {found.items.map((row) => (
                <li key={row.id}>
                  <Button kind="quiet" onPress={() => void open.run(row)}>
                    {t(`staffing.documents.kinds.${row.kind}`)}
                  </Button>
                  <span className="hint">
                    {" "}
                    {t("staffing.documents.added", { date: dates.date(row.added_at.slice(0, 10)) })}
                    {row.expires_on && `, ${t("staffing.documents.expires", { date: dates.date(row.expires_on) })}`}
                  </span>
                </li>
              ))}
            </ul>
          )
        }
      </Loaded>
      {staffId && <Upload staffId={staffId} />}
    </Section>
  );
}

function Upload({ staffId }: { staffId: string }) {
  const { t } = useTranslation();
  const [file, setFile] = useState<File | null>(null);
  const [round, setRound] = useState(0);
  const save = useAction(
    (chosen: File, values: Record<string, string>) =>
      send(
        api.POST("/hr/staff/{staff_id}/documents", {
          params: { path: { staff_id: staffId } },
          ...formOf(chosen, values),
        }),
      ),
    {
      refresh: [HR],
      success: t("staffing.documents.saved"),
      onDone: () => {
        setFile(null);
        setRound((n) => n + 1);
      },
    },
  );
  return (
    <Form
      key={round}
      label={t("staffing.documents.add")}
      error={save.error}
      onSubmit={({ kind = "other", expires_on = "" }) =>
        file && void save.run(file, { kind, ...(expires_on && { expires_on }) })
      }
    >
      <SelectField
        name="kind"
        label={t("staffing.documents.kind")}
        options={DOCUMENT_KINDS.map((k) => ({ value: k, label: t(`staffing.documents.kinds.${k}`) }))}
      />
      <TextField name="expires_on" type="date" label={t("staffing.documents.expiry")} />
      <label className="field">
        {t("staffing.documents.file")}
        <input type="file" accept="application/pdf,image/jpeg,image/png" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
      </label>
      <div className="actions">
        <Button type="submit" isPending={save.pending} isDisabled={!file}>
          {t("staffing.documents.add")}
        </Button>
      </div>
    </Form>
  );
}
