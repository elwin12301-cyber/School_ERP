import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type Assessments, type SchoolSection, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, EmptyState, Form, LinkButton, Notice, Page, SelectField, TextField } from "../../components";
import { Loaded, useAcademic } from "../academics/data";
import { EXAMS, type Period, useExamData, useSectionLabel, useSectionRights, WithPeriod } from "./data";
import { useWarning } from "./MarkSheetPage";

/** Grades of areas without marks, and a remark for each student. For the class teacher. */
export function AssessmentsPage() {
  const { t } = useTranslation();
  const label = useSectionLabel();
  return (
    <WithPeriod>
      {({ section, period }) => (
        <Page
          title={t("exams.remarks.of", { section: label(section), period: period.name })}
          actions={<LinkButton to={`/exams/sections/${section.id}`}>{t("exams.section.back")}</LinkButton>}
        >
          <Loader section={section} period={period} />
        </Page>
      )}
    </WithPeriod>
  );
}

function Loader({ section, period }: { section: SchoolSection; period: Period }) {
  const { t } = useTranslation();
  const may = useSectionRights(section);
  const work = useAcademic(["mine"], () => send(api.GET("/me/teaching")));
  const params = { path: { section_id: section.id }, query: { kind: period.kind, period_id: period.id } };
  const query = useExamData(["assessments", section.id, period.id], () => send(api.GET("/sections/{section_id}/assessments", { params })));
  const own = work.data?.some((w) => w.section_id === section.id && !w.subject_name) ?? false;
  return (
    <Loaded query={query}>
      {(found) =>
        found.students.length ? (
          <Entry found={found} section={section} period={period} changes={may("mark.enter") && (own || may("mark.enter_all"))} />
        ) : (
          <EmptyState>{t("exams.sheet.nobody")}</EmptyState>
        )
      }
    </Loaded>
  );
}

type Props = { found: Assessments; section: SchoolSection; period: Period; changes: boolean };

function Entry({ found, section, period, changes }: Props) {
  const { t } = useTranslation();
  const [typed, setTyped] = useState<Record<string, string>>({});
  const saved = (s: Assessments["students"][number], what: string) =>
    (what === "remark" ? s.remark : s.grades.find((g) => g.area_id === what)?.grade) ?? "";
  const value = (s: Assessments["students"][number], what: string) => typed[`${s.student_id} ${what}`] ?? saved(s, what);
  const fields = [...found.areas.map((a) => a.id), "remark"];
  const changed = found.students.filter((s) => fields.some((f) => value(s, f) !== saved(s, f)));
  useWarning(changed.length > 0);
  const save = useAction(
    () =>
      send(
        api.PUT("/sections/{section_id}/assessments", {
          params: { path: { section_id: section.id } },
          body: {
            kind: period.kind,
            period_id: period.id,
            students: changed.map((s) => ({
              student_id: s.student_id,
              version: s.version,
              grades: found.areas.map((a) => ({ area_id: a.id, grade: value(s, a.id) || null })),
              remark: value(s, "remark").trim() || null,
            })),
          },
        }),
      ),
    { refresh: [EXAMS], success: t("exams.saved"), onDone: () => setTyped({}) },
  );
  const open = changes && !found.published;
  const set = (id: string, what: string, text: string) => setTyped({ ...typed, [`${id} ${what}`]: text });
  return (
    <Form error={save.error} onSubmit={() => void save.run()} label={t("exams.remarks.title")}>
      {found.published && <Notice>{t("exams.remarks.published")}</Notice>}
      {open && <Notice>{t("exams.remarks.advice")}</Notice>}
      <ul className="plain remarks">
        {found.students.map((s) => (
          <li key={s.student_id}>
            <fieldset disabled={!open}>
              <legend>
                {s.roll_number && `${s.roll_number}. `}
                {s.full_name}
              </legend>
              {found.areas.length > 0 && (
                <div className="row">
                  {found.areas.map((a) => (
                    <SelectField
                      key={a.id}
                      label={a.name}
                      value={value(s, a.id)}
                      onChange={(e) => set(s.student_id, a.id, e.target.value)}
                      options={[{ value: "", label: t("exams.remarks.noGrade") }, ...found.grades.map((g) => ({ value: g, label: g }))]}
                    />
                  ))}
                </div>
              )}
              <TextField label={t("exams.remarks.remark")} value={value(s, "remark")} onChange={(v) => set(s.student_id, "remark", v)} maxLength={500} isReadOnly={!open} />
            </fieldset>
          </li>
        ))}
      </ul>
      {open && (
        <div className="savebar">
          <p role="status">{changed.length ? t("exams.sheet.unsaved", { count: changed.length }) : t("exams.remarks.allSaved")}</p>
          <div className="actions">
            <Button type="submit" kind="primary" isPending={save.pending} isDisabled={!changed.length}>
              {t("exams.save")}
            </Button>
          </div>
        </div>
      )}
    </Form>
  );
}
