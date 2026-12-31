import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import {
  type AcademicYear,
  api,
  type SchoolSection,
  send,
  type SectionTeachers,
  type TeacherAssignment,
} from "../../api/client";
import { useAction } from "../../app/actions";
import { today, useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  ConfirmDialog,
  Details,
  Dialog,
  EmptyState,
  Form,
  LinkButton,
  Notice,
  Page,
  Section,
  Status,
  TextField,
} from "../../components";
import { useSchools } from "../schools/useSchools";
import { AssignTeacher } from "./AssignTeacher";
import { ACADEMICS, isOpen, Loaded, useAcademic, useYear } from "./data";

export function SectionPage() {
  const { id = "" } = useParams();
  const section = useAcademic(["section", id], () =>
    send(api.GET("/sections/{section_id}", { params: { path: { section_id: id } } })),
  );
  return <Loaded query={section}>{(found) => <InYear section={found} />}</Loaded>;
}

function InYear({ section }: { section: SchoolSection }) {
  return <Loaded query={useYear(section.year_id)}>{(year) => <SectionDetails section={section} year={year} />}</Loaded>;
}

function SectionDetails({ section, year }: { section: SchoolSection; year: AcademicYear }) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const school = useSchools().data?.find((s) => s.id === year.school_id);
  const campus = school?.campuses.find((c) => c.id === section.campus_id);
  const changeable =
    isOpen(year) &&
    school?.status === "active" &&
    campus?.status === "active" &&
    can("teaching.assign", year.school_id, section.campus_id);
  const name = section.name
    ? t("academics.classAndSection", { name: section.class_name, section: section.name })
    : section.class_name;
  return (
    <Page
      title={name}
      actions={
        <>
          {can("student.view", year.school_id, section.campus_id) && (
            <LinkButton to={`/students/sections/${section.id}`} kind="primary">
              {t("students.title")}
            </LinkButton>
          )}
          <LinkButton to={`/academics/years/${year.id}/classes/${section.class_id}`}>
            {t("academics.backToClass")}
          </LinkButton>
        </>
      }
    >
      {!isOpen(year) && <Notice>{t("academics.closedNotice")}</Notice>}
      <Details
        items={[
          [t("academics.year"), year.name],
          [t("academics.board"), section.board_name],
          [t("academics.campus"), campus?.name ?? ""],
          [t("users.status"), <Status value={section.status} />],
        ]}
      />
      {can("teaching.view", year.school_id, section.campus_id) && (
        <Teachers section={section} year={year} changeable={changeable && section.status === "active"} />
      )}
    </Page>
  );
}

type Changing = { kind: "assign"; subject: Work } | { kind: "end" | "remove"; row: TeacherAssignment } | null;
/** The class teacher's work has no subject. */
export type Work = { id: string | null; name: string };

type TeachersProps = { section: SchoolSection; year: AcademicYear; changeable: boolean };

function Teachers({ section, year, changeable }: TeachersProps) {
  const { t } = useTranslation();
  const [changing, setChanging] = useState<Changing>(null);
  const teachers = useAcademic(["teachers", section.id], () =>
    send(api.GET("/sections/{section_id}/teachers", { params: { path: { section_id: section.id } } })),
  );
  const taught = useAcademic(["year-class", year.id, section.class_id], () =>
    send(
      api.GET("/academic-years/{year_id}/classes/{class_id}", {
        params: { path: { year_id: year.id, class_id: section.class_id } },
      }),
    ),
  );
  const close = () => setChanging(null);
  const work: Work[] = [
    { id: null, name: t("academics.classTeacher") },
    ...(taught.data?.subjects ?? []).map((s) => ({ id: s.id, name: s.name })),
  ];
  return (
    <Loaded query={teachers}>
      {(found) => {
        const past = found.assignments.filter((a) => !isPresent(a) || !work.some((w) => w.id === a.class_subject_id));
        return (
          <>
            <Section title={t("academics.teachers")}>
              <ul className="plain">
                {work.map((w) => (
                  <WorkRow
                    key={w.id ?? "class"}
                    work={w}
                    found={found}
                    year={year}
                    changeable={changeable}
                    onChange={setChanging}
                  />
                ))}
              </ul>
            </Section>
            <Section title={t("academics.earlierTeachers")}>
              {past.length ? <History rows={past} /> : <EmptyState>{t("academics.noEarlierTeachers")}</EmptyState>}
            </Section>
            {changing?.kind === "assign" && (
              <AssignTeacher section={section} year={year} work={changing.subject} onClose={close} />
            )}
            {changing?.kind === "end" && <EndWork row={changing.row} onClose={close} />}
            {changing?.kind === "remove" && <RemoveWork row={changing.row} onClose={close} />}
          </>
        );
      }}
    </Loaded>
  );
}

const isPresent = (row: TeacherAssignment) => row.ends_on === null || row.ends_on >= today();

type RowProps = {
  work: Work;
  found: SectionTeachers;
  year: AcademicYear;
  changeable: boolean;
  onChange: (changing: Changing) => void;
};

function WorkRow({ work, found, year, changeable, onChange }: RowProps) {
  const { t } = useTranslation();
  const dates = useDates();
  const rows = found.assignments.filter((a) => a.class_subject_id === work.id && isPresent(a)).reverse();
  const missing = work.id
    ? found.subjects_without_teacher.some((s) => s.id === work.id)
    : found.needs_class_teacher;
  return (
    <li className="work">
      <div>
        <h3>{work.name}</h3>
        {missing && <Status value="needsTeacher" />}
      </div>
      {rows.length > 0 && (
        <ul className="plain">
          {rows.map((row) => {
            const started = row.starts_on <= today();
            return (
              <li key={row.id}>
                <span>
                  {row.full_name}
                  <span className="hint">
                    {row.ends_on
                      ? dates.range(row.starts_on, row.ends_on)
                      : t("academics.from", { date: dates.date(row.starts_on) })}
                  </span>
                  {year.status === "current" && started && !row.effective && (
                    <span className="hint">{t("academics.noEffect")}</span>
                  )}
                </span>
                {changeable && (
                  <Button
                    aria-label={t(started ? "academics.endNamed" : "academics.removeNamed", {
                      name: row.full_name,
                      work: work.name,
                    })}
                    onPress={() => onChange({ kind: started ? "end" : "remove", row })}
                  >
                    {t(started ? "academics.end" : "common.remove")}
                  </Button>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {changeable && (
        <div>
          <Button
            aria-label={t("academics.assignNamed", { work: work.name })}
            onPress={() => onChange({ kind: "assign", subject: work })}
          >
            {t("academics.assign")}
          </Button>
        </div>
      )}
    </li>
  );
}

function History({ rows }: { rows: TeacherAssignment[] }) {
  const { t } = useTranslation();
  const dates = useDates();
  return (
    <ul className="plain">
      {rows.map((row) => (
        <li key={row.id}>
          <span>
            {row.full_name}
            <span className="hint">{row.subject_name ?? t("academics.classTeacher")}</span>
          </span>
          <span>{dates.range(row.starts_on, row.ends_on ?? row.starts_on)}</span>
        </li>
      ))}
    </ul>
  );
}

function EndWork({ row, onClose }: { row: TeacherAssignment; onClose: () => void }) {
  const { t } = useTranslation();
  const end = useAction(
    (last_day: string) =>
      send(
        api.POST("/teacher-assignments/{assignment_id}/end", {
          params: { path: { assignment_id: row.id } },
          body: { last_day },
        }),
      ),
    { refresh: [ACADEMICS], success: t("academics.workEnded"), onDone: onClose },
  );
  return (
    <Dialog title={t("academics.endTitle", { name: row.full_name })} onClose={onClose}>
      <Form error={end.error} onSubmit={(v) => void end.run(v.last_day ?? "")}>
        <TextField
          name="last_day"
          type="date"
          label={t("academics.lastDay")}
          hint={t("academics.lastDayHint")}
          defaultValue={today()}
          isRequired
        />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={end.pending}>
            {t("academics.end")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function RemoveWork({ row, onClose }: { row: TeacherAssignment; onClose: () => void }) {
  const { t } = useTranslation();
  const remove = useAction(
    () => send(api.DELETE("/teacher-assignments/{assignment_id}", { params: { path: { assignment_id: row.id } } })),
    { refresh: [ACADEMICS], success: t("academics.workRemoved"), onDone: onClose },
  );
  return (
    <ConfirmDialog
      title={t("academics.removeTitle", { name: row.full_name })}
      action={t("common.remove")}
      pending={remove.pending}
      error={remove.error}
      onConfirm={() => void remove.run()}
      onClose={onClose}
    >
      {t("academics.removeText")}
    </ConfirmDialog>
  );
}
