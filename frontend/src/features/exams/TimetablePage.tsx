import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type Exam, type ExamTimetable, send, type YearClass } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, Dialog, EmptyState, FieldGroup, Form, LinkButton, Loading, Notice, Page, Section, SelectField, TextField } from "../../components";
import { Loaded, useYearClasses } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { EXAMS, useExamData } from "./data";
import { ExamChoice, useExamChoice } from "./ProgressPage";

export function TimetablePage() {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const found = useStudentSchools("exam.view");
  const chosen = useExamChoice(found.school?.id);
  const [only, setOnly] = useState("");
  if (found.query.isPending || chosen.years.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  const changes = can("exam.schedule", found.school.id) && chosen.year?.status !== "closed";
  return (
    <Page
      title={t("exams.timetable.title")}
      actions={
        <>
          <Button kind="primary" onPress={() => window.print()}>
            {t("exams.timetable.print")}
          </Button>
          <LinkButton to="/exams">{t("exams.back")}</LinkButton>
        </>
      }
    >
      <div className="filters no-print">
        <SchoolChoice found={found} />
        <ExamChoice chosen={chosen} />
      </div>
      {chosen.exam && chosen.year ? (
        <Papers key={chosen.exam.id} exam={chosen.exam} yearId={chosen.year.id} changes={changes} only={only} onOnly={setOnly} />
      ) : chosen.exams.isPending && chosen.year ? (
        <Loading />
      ) : (
        <EmptyState>{t("exams.noExams")}</EmptyState>
      )}
    </Page>
  );
}

type Papers_ = ExamTimetable["classes"][number];
type PapersProps = { exam: Exam; yearId: string; changes: boolean; only: string; onOnly: (id: string) => void };

function Papers({ exam, yearId, changes, only, onOnly }: PapersProps) {
  const { t } = useTranslation();
  const dates = useDates();
  const classes = useYearClasses(yearId);
  const query = useExamData(["timetable", exam.id], () => send(api.GET("/exams/{exam_id}/timetable", { params: { path: { exam_id: exam.id } } })));
  const [editing, setEditing] = useState<Papers_ | null>(null);
  const subjectsOf = (id: string) => classes.data?.find((c) => c.class_id === id)?.subjects ?? [];
  return (
    <Loaded query={query}>
      {(found) => {
        const rows = found.classes.filter((c) => subjectsOf(c.class_id).length || c.papers.length);
        return (
          <>
            <p>
              <strong>{exam.name}</strong>, {dates.range(exam.starts_on, exam.ends_on)}
            </p>
            {rows.length > 1 && (
              <div className="filters no-print">
                <SelectField
                  label={t("exams.timetable.class")}
                  value={only}
                  onChange={(e) => onOnly(e.target.value)}
                  options={[{ value: "", label: t("common.any") }, ...rows.map((c) => ({ value: c.class_id, label: c.class_name }))]}
                />
              </div>
            )}
            {rows
              .filter((c) => !only || !rows.some((x) => x.class_id === only) || c.class_id === only)
              .map((c) => {
                const subject = (id: string) => subjectsOf(c.class_id).find((s) => s.id === id)?.name ?? "";
                const off = c.papers.filter((p) => c.days_off.includes(p.on));
                return (
                  <Section key={c.class_id} title={c.class_name}>
                    {off.length > 0 && <Notice>{t("exams.timetable.dayOff", { dates: [...new Set(off.map((p) => dates.date(p.on)))].join("; ") })}</Notice>}
                    {!c.papers.length && <EmptyState>{t("exams.timetable.none")}</EmptyState>}
                    <ul className="plain">
                      {c.papers.map((p) => (
                        <li key={`${p.class_subject_id} ${p.on} ${p.starts_at}`}>
                          <span>
                            {[subject(p.class_subject_id), p.title].filter(Boolean).join(", ")}
                            {p.room && <span className="hint">{t("exams.timetable.roomIs", { room: p.room })}</span>}
                          </span>
                          <span>{t("exams.timetable.when", { date: dates.date(p.on), from: p.starts_at, to: p.ends_at })}</span>
                        </li>
                      ))}
                    </ul>
                    {changes && subjectsOf(c.class_id).length > 0 && (
                      <div className="no-print">
                        <Button aria-label={t("exams.timetable.editNamed", { name: c.class_name })} onPress={() => setEditing(c)}>
                          {t("exams.timetable.edit")}
                        </Button>
                      </div>
                    )}
                  </Section>
                );
              })}
            {!rows.length && !classes.isPending && <EmptyState>{t("exams.setup.noClasses")}</EmptyState>}
            {editing && <Edit exam={exam} item={editing} subjects={subjectsOf(editing.class_id)} onClose={() => setEditing(null)} />}
          </>
        );
      }}
    </Loaded>
  );
}

type Row = { key: string; class_subject_id: string; on: string; starts_at: string; ends_at: string; room: string; title: string };

function Edit({ exam, item, subjects, onClose }: { exam: Exam; item: Papers_; subjects: YearClass["subjects"]; onClose: () => void }) {
  const { t } = useTranslation();
  const [rows, setRows] = useState<Row[]>(() =>
    item.papers.length
      ? item.papers.map((p) => ({ ...p, key: crypto.randomUUID(), room: p.room ?? "", title: p.title ?? "" }))
      : subjects.map((s) => ({ key: s.id, class_subject_id: s.id, on: "", starts_at: "09:00", ends_at: "12:00", room: "", title: "" })),
  );
  const save = useAction(
    () =>
      send(
        api.PUT("/exams/{exam_id}/timetable/{class_id}", {
          params: { path: { exam_id: exam.id, class_id: item.class_id } },
          body: {
            version: item.version,
            papers: rows.map((r) => ({
              class_subject_id: r.class_subject_id,
              on: r.on,
              starts_at: r.starts_at,
              ends_at: r.ends_at,
              room: r.room.trim() || null,
              title: r.title.trim() || null,
            })),
          },
        }),
      ),
    { refresh: [EXAMS], success: t("exams.saved"), onDone: onClose },
  );
  const set = (i: number, change: Partial<Row>) => setRows(rows.map((r, n) => (n === i ? { ...r, ...change } : r)));
  const last = rows[rows.length - 1];
  return (
    <Dialog title={t("exams.timetable.editNamed", { name: item.class_name })} onClose={onClose}>
      <Form error={save.error} onSubmit={() => void save.run()}>
        <p className="hint">{t("exams.timetable.hint")}</p>
        <FieldGroup legend={t("exams.timetable.papers")} errorName="papers" columns={false}>
          {rows.map((r, i) => {
            const name = subjects.find((s) => s.id === r.class_subject_id)?.name ?? "";
            return (
              <div key={r.key} className="row" role="group" aria-label={t("exams.timetable.paper", { number: i + 1, subject: name })}>
                <SelectField
                  label={t("exams.card.subject")}
                  value={r.class_subject_id}
                  onChange={(e) => set(i, { class_subject_id: e.target.value })}
                  options={subjects.map((s) => ({ value: s.id, label: s.name }))}
                />
                <TextField type="date" label={t("attendance.date")} value={r.on} onChange={(on) => set(i, { on })} isRequired />
                <TextField type="time" label={t("exams.timetable.from")} value={r.starts_at} onChange={(starts_at) => set(i, { starts_at })} isRequired />
                <TextField type="time" label={t("exams.timetable.to")} value={r.ends_at} onChange={(ends_at) => set(i, { ends_at })} isRequired />
                <TextField label={t("exams.timetable.part")} value={r.title} onChange={(title) => set(i, { title })} maxLength={200} />
                <TextField label={t("exams.timetable.room")} value={r.room} onChange={(room) => set(i, { room })} maxLength={200} />
                <Button kind="quiet" aria-label={t("exams.timetable.remove", { number: i + 1, subject: name })} onPress={() => setRows(rows.filter((_, n) => n !== i))}>
                  {t("common.remove")}
                </Button>
              </div>
            );
          })}
          <div>
            <Button
              onPress={() =>
                setRows([
                  ...rows,
                  {
                    key: crypto.randomUUID(),
                    class_subject_id: subjects[0]?.id ?? "",
                    on: "",
                    starts_at: last?.starts_at ?? "09:00",
                    ends_at: last?.ends_at ?? "12:00",
                    room: "",
                    title: "",
                  },
                ])
              }
            >
              {t("exams.timetable.add")}
            </Button>
          </div>
        </FieldGroup>
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("exams.timetable.save")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
