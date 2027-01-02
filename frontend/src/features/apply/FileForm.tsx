import { useState } from "react";
import { useTranslation } from "react-i18next";

import type { ApiError, AdmissionDocument } from "../../api/client";
import { Button, Form, SelectField } from "../../components";
import { DOCUMENTS } from "../admissions/data";

type Props = { first?: AdmissionDocument; pending: boolean; error: ApiError | null; onAdd: (kind: AdmissionDocument, file: File) => void };

/** One file at a time, with what it is. */
export function FileForm({ first, pending, error, onAdd }: Props) {
  const { t } = useTranslation();
  const [kind, setKind] = useState<AdmissionDocument>(first ?? "birth_certificate");
  const [file, setFile] = useState<File | null>(null);
  return (
    <Form error={error} onSubmit={() => file && onAdd(kind, file)} label={t("apply.files.add")}>
      <SelectField
        label={t("apply.files.kind")}
        value={kind}
        onChange={(e) => setKind(e.target.value as AdmissionDocument)}
        options={DOCUMENTS.map((d) => ({ value: d, label: t(`admissions.documents.${d}`) }))}
      />
      <div className="field">
        <label htmlFor="applicant-file">{t("apply.files.file")}</label>
        <span className="hint">{t("apply.files.hint")}</span>
        <input id="applicant-file" type="file" name="file" accept="application/pdf,image/jpeg,image/png,image/webp" required onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
      </div>
      <div className="actions">
        <Button type="submit" isPending={pending}>
          {t("apply.files.add")}
        </Button>
      </div>
    </Form>
  );
}
