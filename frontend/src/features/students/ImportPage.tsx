import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type Campus, type School, send, type StudentImport } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import {
  Button,
  CheckField,
  Details,
  EmptyState,
  FieldGroup,
  Form,
  LinkButton,
  Loading,
  Notice,
  Page,
  Section,
  SelectField,
  Status,
} from "../../components";
import { Loaded, usualYear } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { FileField } from "./FileField";
import { formOf, saveFile, SchoolChoice, STUDENTS, useOpenYears, useRecords, useStudentSchools } from "./data";

const XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";

export function ImportPage() {
  const { t } = useTranslation();
  const found = useStudentSchools("student.import");
  const [campus, setCampus] = useState("");
  const chosen = found.campuses.find((c) => c.id === campus) ?? found.campuses[0];
  if (found.query.isPending) return <Loading />;
  if (!found.school || !chosen) return <NotFound />;
  return (
    <Page title={t("students.import.title")} actions={<LinkButton to="/students">{t("students.back")}</LinkButton>}>
      <Notice>{t("students.import.warning")}</Notice>
      <SchoolChoice found={found} />
      {found.campuses.length > 1 && (
        <SelectField
          label={t("academics.campus")}
          value={chosen.id}
          onChange={(e) => setCampus(e.target.value)}
          options={found.campuses.map((c) => ({ value: c.id, label: c.name }))}
        />
      )}
      <Steps key={chosen.id} school={found.school} campus={chosen} />
    </Page>
  );
}

const BUSY = ["checking", "saving"];

function Steps({ school, campus }: { school: School; campus: Campus }) {
  const { t } = useTranslation();
  const dates = useDates();
  const [current, setCurrent] = useState<string | null>(null);
  const [year, setYear] = useState("");
  const years = useOpenYears(school.id);
  const chosen = year || (years.data ? usualYear(years.data)?.id : "") || "";
  const params = { path: { campus_id: campus.id } };
  const list = useRecords(["imports", campus.id], () => send(api.GET("/campuses/{campus_id}/student-imports", { params })));
  const template = useAction(async () => {
    const data = await send(api.GET("/campuses/{campus_id}/student-imports/template", { params, parseAs: "blob" }));
    saveFile(data as unknown as Blob, "student-template.xlsx");
  });
  const upload = useAction(
    (file: File) =>
      send(api.POST("/campuses/{campus_id}/student-imports", { params, ...formOf(file, { year_id: chosen }) })),
    { refresh: [STUDENTS], onDone: (row) => setCurrent(row.id) },
  );
  const waiting = list.data?.find((i) => [...BUSY, "problems", "ready"].includes(i.status));
  const shown = current ?? waiting?.id;
  if (years.data && !years.data.length) return <EmptyState>{t("students.import.noYear")}</EmptyState>;
  return (
    <>
      <Section title={t("students.import.step1")}>
        <p>{t("students.import.templateText")}</p>
        <div>
          <Button isPending={template.pending} onPress={() => void template.run()}>
            {t("students.import.template")}
          </Button>
        </div>
      </Section>
      <Section title={t("students.import.step2")}>
        <FileField
          key={shown}
          label={t("students.import.file")}
          hint={t("students.import.fileHint")}
          accept={`.xlsx,${XLSX}`}
          action={t("students.import.check")}
          pending={upload.pending}
          error={upload.error}
          onUpload={(file) => void upload.run(file)}
        >
          <SelectField
            label={t("academics.year")}
            value={chosen}
            onChange={(e) => setYear(e.target.value)}
            options={(years.data ?? []).map((y) => ({ value: y.id, label: y.name }))}
          />
        </FileField>
      </Section>
      {shown && <Current key={shown} id={shown} />}
      <Section title={t("students.import.earlier")}>
        <Loaded query={list}>
          {(rows) =>
            rows.length ? (
              <ul className="plain">
                {rows.map((row) => (
                  <li key={row.id}>
                    <span>
                      {row.file_name} <Status value={row.status} />
                      <span className="hint">
                        {t("students.import.by", { name: row.started_by, date: dates.long(row.created_at) })}
                      </span>
                    </span>
                    {row.status === "saved" && <span>{t("students.import.savedCount", { count: row.students ?? 0 })}</span>}
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState>{t("students.import.none")}</EmptyState>
            )
          }
        </Loaded>
      </Section>
    </>
  );
}

function Current({ id }: { id: string }) {
  const { t } = useTranslation();
  const query = useQuery({
    queryKey: [STUDENTS, "import", id],
    queryFn: () => send(api.GET("/student-imports/{import_id}", { params: { path: { import_id: id } } })),
    refetchInterval: (q) => (q.state.data && !BUSY.includes(q.state.data.status) ? false : 1500),
  });
  return (
    <Section title={t("students.import.step3")}>
      <Loaded query={query}>
        {(row) => (
          <>
            <p role="status">
              {row.file_name}: {t(`students.import.states.${row.status}`)}
            </p>
            {!BUSY.includes(row.status) && row.rows !== null && <Counts row={row} />}
            {row.status === "problems" && <Problems row={row} />}
            {row.status === "ready" && <Confirm row={row} />}
          </>
        )}
      </Loaded>
    </Section>
  );
}

function Counts({ row }: { row: StudentImport }) {
  const { t } = useTranslation();
  return (
    <>
      <Details
        items={[
          [t("students.import.rows"), row.rows ?? 0],
          [t("students.import.newStudents"), row.students ?? 0],
          [t("students.guardians"), row.guardians ?? 0],
          [t("students.import.places"), row.places ?? 0],
        ]}
      />
      {row.left_out.length > 0 && <p>{t("students.import.leftOut", { count: row.left_out.length, rows: row.left_out.join(", ") })}</p>}
    </>
  );
}

function Problems({ row }: { row: StudentImport }) {
  const { t, i18n } = useTranslation();
  const cancel = useCancel(row);
  return (
    <>
      <Notice kind="error">{t("students.import.problemCount", { count: row.problem_count ?? 0 })}</Notice>
      <table role="table" aria-label={t("students.import.problems")}>
        <thead role="rowgroup">
          <tr role="row">
            {["row", "column", "problem"].map((c) => (
              <th key={c} role="columnheader" scope="col">
                {t(`students.import.headings.${c}`)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody role="rowgroup">
          {row.problems.map((p, i) => (
            <tr key={i} role="row">
              <td role="cell" data-title={t("students.import.headings.row")}>
                <div>{p.row || t("students.import.wholeFile")}</div>
              </td>
              <td role="cell" data-title={t("students.import.headings.column")}>
                <div>{p.column}</div>
              </td>
              <td role="cell" data-title={t("students.import.headings.problem")}>
                <div>
                  {i18n.exists(`students.import.codes.${p.code}`) ? t(`students.import.codes.${p.code}`) : t("fieldErrors.other")}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p>{t("students.import.correct")}</p>
      <div>{cancel}</div>
    </>
  );
}

function useCancel(row: StudentImport) {
  const { t } = useTranslation();
  const cancel = useAction(
    () => send(api.POST("/student-imports/{import_id}/cancel", { params: { path: { import_id: row.id } } })),
    { refresh: [STUDENTS], success: t("students.import.cancelled") },
  );
  return (
    <Button kind="quiet" isPending={cancel.pending} onPress={() => void cancel.run()}>
      {t("students.import.cancel")}
    </Button>
  );
}

function Confirm({ row }: { row: StudentImport }) {
  const { t } = useTranslation();
  const [same, setSame] = useState<readonly string[]>(row.shared_guardians.map((g) => g.key));
  const cancel = useCancel(row);
  const confirm = useAction(
    () =>
      send(
        api.POST("/student-imports/{import_id}/confirm", {
          params: { path: { import_id: row.id } },
          body: {
            version: row.version,
            separate: row.shared_guardians.map((g) => g.key).filter((k) => !same.includes(k)),
          },
        }),
      ),
    { refresh: [STUDENTS] },
  );
  return (
    <Form error={confirm.error} onSubmit={() => void confirm.run()}>
      {row.shared_guardians.length > 0 && (
        <FieldGroup legend={t("students.import.shared")} errorName="separate" columns={false}>
          <p className="hint">{t("students.import.sharedHint")}</p>
          {row.shared_guardians.map((g) => (
            <CheckField
              key={g.key}
              label={`${g.full_name}, ${g.phone}`}
              hint={t(g.existing ? "students.import.sharedExisting" : "students.import.sharedRows", { rows: g.rows.join(", ") })}
              isSelected={same.includes(g.key)}
              onChange={(on) => setSame(on ? [...same, g.key] : same.filter((k) => k !== g.key))}
            />
          ))}
        </FieldGroup>
      )}
      <div className="actions">
        <Button type="submit" kind="primary" isPending={confirm.pending}>
          {t("students.import.confirm", { count: row.students ?? 0 })}
        </Button>
        {cancel}
      </div>
    </Form>
  );
}
