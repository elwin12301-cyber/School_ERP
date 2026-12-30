import { use, useState } from "react";
import { FormValidationContext } from "react-aria-components";
import { useTranslation } from "react-i18next";

import { type AcademicYear, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, ChangedNotice, Dialog, Form, TextField } from "../../components";
import { ACADEMICS, useSeenVersion } from "./data";

export type TermRow = { key: string; id?: string; name: string; starts_on: string; ends_on: string };

export const emptyTerm = (): TermRow => ({ key: crypto.randomUUID(), name: "", starts_on: "", ends_on: "" });

/** The terms as typed. Fields keep their row's key, so removing one row does not mix up the others. */
export function readTerms(rows: TermRow[], values: Record<string, string>) {
  return rows.map((row) => ({
    ...(row.id ? { id: row.id } : {}),
    name: values[`${row.key}.name`] ?? "",
    starts_on: values[`${row.key}.starts_on`] ?? "",
    ends_on: values[`${row.key}.ends_on`] ?? "",
  }));
}

type Props = { schoolId: string; year?: AcademicYear; onClose: (saved?: AcademicYear) => void };

export function YearForm({ schoolId, year, onClose }: Props) {
  const { t } = useTranslation();
  const dates = useDates();
  const [rows, setRows] = useState<TermRow[]>(() =>
    year ? year.terms.map((term) => ({ ...term, key: term.id })) : [],
  );
  const save = useAction(
    (v: Record<string, string>, version: number) => {
      const body = { name: v.name ?? "", starts_on: v.starts_on ?? "", ends_on: v.ends_on ?? "" };
      const terms = readTerms(rows, v);
      return year
        ? send(
            api.PATCH("/academic-years/{year_id}", {
              params: { path: { year_id: year.id } },
              body: { ...body, version, terms },
            }),
          )
        : send(
            api.POST("/schools/{school_id}/academic-years", {
              params: { path: { school_id: schoolId } },
              body: { ...body, terms },
            }),
          );
    },
    { refresh: [ACADEMICS], success: t("academics.yearSaved"), onDone: onClose },
  );
  const version = useSeenVersion(year?.version ?? 0, save.error);
  return (
    <Dialog title={t(year ? "academics.editYear" : "academics.addYear")} onClose={() => onClose()}>
      {year && (
        <ChangedNotice
          error={save.error}
          refresh={ACADEMICS}
          items={[
            [t("academics.yearName"), year.name],
            [t("academics.dates"), dates.range(year.starts_on, year.ends_on)],
            ...year.terms.map((x) => [x.name, dates.range(x.starts_on, x.ends_on)] as [string, string]),
          ]}
        />
      )}
      <Form error={save.error} onSubmit={(v) => void save.run(v, version)}>
        <TextField
          name="name"
          label={t("academics.yearName")}
          hint={t("academics.yearNameHint")}
          defaultValue={year?.name}
          isRequired
          maxLength={200}
          autoFocus
        />
        <TextField name="starts_on" type="date" label={t("academics.starts")} defaultValue={year?.starts_on} isRequired />
        <TextField name="ends_on" type="date" label={t("academics.ends")} defaultValue={year?.ends_on} isRequired />
        <TermRows rows={rows} onChange={setRows} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("academics.saveYear")}
          </Button>
          <Button onPress={() => onClose()}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

export function TermRows({ rows, onChange }: { rows: TermRow[]; onChange: (rows: TermRow[]) => void }) {
  const { t } = useTranslation();
  const problem = (use(FormValidationContext) as Record<string, string> | null)?.terms;
  return (
    <fieldset aria-describedby={problem ? "terms-error" : undefined}>
      <legend>
        {t("academics.terms")} <span className="optional">{t("common.optional")}</span>
      </legend>
      {problem && (
        <p className="field-error" id="terms-error">
          {problem}
        </p>
      )}
      <div className="rows">
        {rows.map((row, i) => (
          <div className="row" key={row.key} role="group" aria-label={t("academics.termNumber", { number: i + 1 })}>
            <TextField name={`${row.key}.name`} label={t("academics.termName")} defaultValue={row.name} isRequired maxLength={200} />
            <TextField name={`${row.key}.starts_on`} type="date" label={t("academics.starts")} defaultValue={row.starts_on} isRequired />
            <TextField name={`${row.key}.ends_on`} type="date" label={t("academics.ends")} defaultValue={row.ends_on} isRequired />
            <Button
              kind="quiet"
              aria-label={t("academics.removeTermNumber", { number: i + 1 })}
              onPress={() => onChange(rows.filter((r) => r.key !== row.key))}
            >
              {t("common.remove")}
            </Button>
          </div>
        ))}
        {rows.length < 12 && (
          <div>
            <Button onPress={() => onChange([...rows, emptyTerm()])}>{t("academics.addTerm")}</Button>
          </div>
        )}
      </div>
    </fieldset>
  );
}
