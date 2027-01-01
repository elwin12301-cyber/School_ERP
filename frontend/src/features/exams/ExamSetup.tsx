import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type AcademicYear, api, type Exam, type ExamArea, type ExamSettings, type GradingScale, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  CheckField,
  ConfirmDialog,
  Dialog,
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
  TextField,
} from "../../components";
import { Loaded, useClassName, usualYear, useYearClasses, useYears } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { EXAMS, useAreas, useExamData, useExams, useScales } from "./data";

export function ExamSetup() {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const found = useStudentSchools("exam.view");
  const school = found.school;
  const years = useYears(school?.id);
  const [chosen, setChosen] = useState("");
  if (found.query.isPending) return <Loading />;
  if (!school) return <NotFound />;
  const changes = can("exam.settings", school.id) && school.status === "active";
  return (
    <Page title={t("exams.setup.title")} actions={<LinkButton to="/exams">{t("exams.back")}</LinkButton>}>
      {changes && <Notice>{t("exams.setup.advice")}</Notice>}
      <SchoolChoice found={found} />
      <Scales schoolId={school.id} changes={changes} />
      <Loaded query={years}>
        {(list) => {
          const year = list.find((y) => y.id === chosen) ?? usualYear(list);
          if (!year) return <EmptyState>{t("students.import.noYear")}</EmptyState>;
          const open = changes && year.status !== "closed";
          return (
            <>
              <SelectField
                label={t("academics.year")}
                value={year.id}
                onChange={(e) => setChosen(e.target.value)}
                options={list.map((y) => ({ value: y.id, label: y.name }))}
              />
              <ExamList key={year.id} year={year} changes={open} />
              <Plans year={year} changes={open} />
            </>
          );
        }}
      </Loaded>
      <Areas schoolId={school.id} changes={changes} />
      {changes && <Settings schoolId={school.id} />}
    </Page>
  );
}

function SaveButtons({ pending, onClose, children }: { pending: boolean; onClose: () => void; children?: React.ReactNode }) {
  const { t } = useTranslation();
  return (
    <div className="actions">
      <Button type="submit" kind="primary" isPending={pending}>
        {t("exams.save")}
      </Button>
      {children}
      <Button onPress={onClose}>{t("common.cancel")}</Button>
    </div>
  );
}

function ExamList({ year, changes }: { year: AcademicYear; changes: boolean }) {
  const { t } = useTranslation();
  const dates = useDates();
  const query = useExams(year.id);
  const [editing, setEditing] = useState<Exam | "new" | null>(null);
  const [deleting, setDeleting] = useState<Exam | null>(null);
  const remove = useAction(
    (exam_id: string) => send(api.DELETE("/exams/{exam_id}", { params: { path: { exam_id } } })),
    { refresh: [EXAMS], success: t("exams.setup.deleted"), onDone: () => setDeleting(null) },
  );
  return (
    <Section title={t("exams.setup.exams")}>
      <Loaded query={query}>
        {(rows) => (
          <>
            {!rows.length && <EmptyState>{t("exams.setup.noExams")}</EmptyState>}
            <ul className="plain">
              {rows.map((e) => (
                <li key={e.id}>
                  <span>
                    {e.name}
                    <span className="hint">
                      {[dates.range(e.starts_on, e.ends_on), year.terms.find((x) => x.id === e.term_id)?.name].filter(Boolean).join(", ")}
                    </span>
                  </span>
                  {changes && (
                    <span className="actions">
                      <Button aria-label={t("academics.editNamed", { name: e.name })} onPress={() => setEditing(e)}>
                        {t("common.edit")}
                      </Button>
                      <Button kind="quiet" aria-label={t("exams.setup.deleteNamed", { name: e.name })} onPress={() => setDeleting(e)}>
                        {t("common.remove")}
                      </Button>
                    </span>
                  )}
                </li>
              ))}
            </ul>
            {changes && (
              <div>
                <Button onPress={() => setEditing("new")}>{t("exams.setup.addExam")}</Button>
              </div>
            )}
            {editing && <ExamForm year={year} now={editing === "new" ? null : editing} count={rows.length} onClose={() => setEditing(null)} />}
          </>
        )}
      </Loaded>
      {deleting && (
        <ConfirmDialog
          title={t("exams.setup.deleteNamed", { name: deleting.name })}
          action={t("common.remove")}
          danger
          pending={remove.pending}
          error={remove.error}
          onConfirm={() => void remove.run(deleting.id)}
          onClose={() => setDeleting(null)}
        >
          <p>{t("exams.setup.deleteHint")}</p>
        </ConfirmDialog>
      )}
    </Section>
  );
}

function ExamForm({ year, now, count, onClose }: { year: AcademicYear; now: Exam | null; count: number; onClose: () => void }) {
  const { t } = useTranslation();
  const save = useAction(
    async (v: Record<string, string>) => {
      const body = { name: v.name ?? "", starts_on: v.starts_on ?? "", ends_on: v.ends_on ?? "", term_id: v.term_id || null };
      if (now) {
        const params = { path: { exam_id: now.id } };
        await send(api.PATCH("/exams/{exam_id}", { params, body: { ...body, version: now.version, position: Number(v.position ?? now.position) } }));
      } else await send(api.POST("/academic-years/{year_id}/exams", { params: { path: { year_id: year.id } }, body }));
    },
    { refresh: [EXAMS], success: t("exams.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t(now ? "exams.setup.editExam" : "exams.setup.addExam")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <TextField name="name" label={t("students.name")} hint={t("exams.setup.nameHint")} defaultValue={now?.name} isRequired maxLength={200} autoFocus />
        <TextField name="starts_on" type="date" label={t("exams.setup.firstDay")} defaultValue={now?.starts_on} isRequired />
        <TextField name="ends_on" type="date" label={t("exams.setup.lastDay")} defaultValue={now?.ends_on} isRequired />
        {year.terms.length > 0 && (
          <SelectField
            name="term_id"
            label={t("exams.setup.term")}
            defaultValue={now?.term_id ?? ""}
            options={[{ value: "", label: t("exams.setup.noTerm") }, ...year.terms.map((x) => ({ value: x.id, label: x.name }))]}
          />
        )}
        {now && count > 1 && (
          <TextField
            name="position"
            label={t("exams.setup.place")}
            hint={t("exams.setup.placeHint")}
            defaultValue={String(now.position)}
            isRequired
            inputMode="numeric"
            pattern="[0-9]{1,3}"
          />
        )}
        <SaveButtons pending={save.pending} onClose={onClose} />
      </Form>
    </Dialog>
  );
}

function Plans({ year, changes }: { year: AcademicYear; changes: boolean }) {
  const { t } = useTranslation();
  const query = useYearClasses(year.id);
  const name = useClassName(query.data ?? []);
  return (
    <Section title={t("exams.setup.plans")}>
      <p className="hint">{t("exams.setup.plansHint")}</p>
      <Loaded query={query}>
        {(rows) => {
          const used = rows.filter((c) => c.subjects.length);
          if (!used.length) return <EmptyState>{t("exams.setup.noClasses")}</EmptyState>;
          return (
            <ul className="plain">
              {used.map((c) => (
                <li key={c.class_id}>
                  <span>{name(c)}</span>
                  <LinkButton to={`/exams/plans/${year.id}/${c.class_id}`}>
                    {t(changes ? "exams.setup.planNamed" : "exams.setup.seePlan", { name: name(c) })}
                  </LinkButton>
                </li>
              ))}
            </ul>
          );
        }}
      </Loaded>
    </Section>
  );
}

const USUAL = {
  scholastic: [["A1", 91], ["A2", 81], ["B1", 71], ["B2", 61], ["C1", 51], ["C2", 41], ["D", 33], ["E", 0]],
  co_scholastic: [["A", 0], ["B", 0], ["C", 0]],
} as const;

function Scales({ schoolId, changes }: { schoolId: string; changes: boolean }) {
  const { t } = useTranslation();
  const query = useScales(schoolId);
  const [editing, setEditing] = useState<GradingScale | "new" | null>(null);
  return (
    <Section title={t("exams.setup.scales")}>
      <Loaded query={query}>
        {(rows) => (
          <>
            {!rows.length && <EmptyState>{t("exams.setup.noScales")}</EmptyState>}
            <ul className="plain">
              {rows.map((s) => (
                <li key={s.id}>
                  <span>
                    {s.name} {s.status === "inactive" && <Status value="inactive" />}
                    <span className="hint">
                      {s.bands
                        .map((b) => (s.kind === "scholastic" ? t("exams.setup.band", { grade: b.grade, from: b.from_percent }) : b.grade))
                        .join(", ")}
                    </span>
                  </span>
                  {changes && (
                    <Button aria-label={t("academics.editNamed", { name: s.name })} onPress={() => setEditing(s)}>
                      {t("common.edit")}
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          </>
        )}
      </Loaded>
      {changes && (
        <div>
          <Button onPress={() => setEditing("new")}>{t("exams.setup.addScale")}</Button>
        </div>
      )}
      {editing && <ScaleForm schoolId={schoolId} now={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}
    </Section>
  );
}

type Kind = GradingScale["kind"];
const rowsOf = (kind: Kind) => USUAL[kind].map(([grade, from], i) => ({ key: i, grade: grade as string, from: String(from), description: "" }));

function ScaleForm({ schoolId, now, onClose }: { schoolId: string; now: GradingScale | null; onClose: () => void }) {
  const { t } = useTranslation();
  const [kind, setKind] = useState<Kind>(now?.kind ?? "scholastic");
  const [rows, setRows] = useState(
    now ? now.bands.map((b, i) => ({ key: i, grade: b.grade, from: String(b.from_percent), description: b.description ?? "" })) : rowsOf(kind),
  );
  const fixed = now?.in_use ?? false;
  const save = useAction(
    async (v: Record<string, string>, status?: "active" | "inactive") => {
      const bands = rows.map((r) => ({
        grade: r.grade,
        from_percent: kind === "scholastic" ? Number(r.from) : 0,
        description: r.description.trim() || null,
      }));
      if (now) {
        const params = { path: { grading_scale_id: now.id } };
        const change = status ? { status } : { name: v.name, ...(fixed ? {} : { bands }) };
        await send(api.PATCH("/grading-scales/{grading_scale_id}", { params, body: { version: now.version, ...change } }));
      } else {
        const params = { path: { school_id: schoolId } };
        await send(api.POST("/schools/{school_id}/grading-scales", { params, body: { name: v.name ?? "", kind, bands } }));
      }
    },
    { refresh: [EXAMS], success: t("exams.saved"), onDone: onClose },
  );
  const set = (i: number, change: Partial<(typeof rows)[number]>) => setRows(rows.map((r, n) => (n === i ? { ...r, ...change } : r)));
  const other = now?.status === "active" ? "inactive" : "active";
  return (
    <Dialog title={t(now ? "exams.setup.editScale" : "exams.setup.addScale")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <TextField name="name" label={t("students.name")} defaultValue={now?.name} isRequired maxLength={200} autoFocus />
        {!now && (
          <SelectField
            label={t("exams.setup.for")}
            value={kind}
            onChange={(e) => {
              setKind(e.target.value as Kind);
              setRows(rowsOf(e.target.value as Kind));
            }}
            options={(["scholastic", "co_scholastic"] as const).map((k) => ({ value: k, label: t(`exams.setup.scaleKinds.${k}`) }))}
          />
        )}
        {fixed ? (
          <Notice>{t("exams.setup.scaleInUse")}</Notice>
        ) : (
          <FieldGroup legend={t("exams.setup.grades")} errorName="bands" columns={false}>
            {rows.map((r, i) => (
              <div key={r.key} className="band" role="group" aria-label={t("exams.setup.gradeNumber", { number: i + 1 })}>
                <TextField label={t("exams.grade")} value={r.grade} onChange={(grade) => set(i, { grade })} isRequired maxLength={20} />
                {kind === "scholastic" && (
                  <TextField
                    label={t("exams.setup.from")}
                    value={r.from}
                    onChange={(from) => set(i, { from })}
                    isRequired
                    inputMode="numeric"
                    pattern="[0-9]{1,3}"
                    maxLength={3}
                  />
                )}
                {rows.length > 1 && (
                  <Button
                    kind="quiet"
                    aria-label={t("exams.setup.removeGrade", { grade: r.grade || i + 1 })}
                    onPress={() => setRows(rows.filter((_, n) => n !== i))}
                  >
                    {t("common.remove")}
                  </Button>
                )}
              </div>
            ))}
            <div>
              <Button onPress={() => setRows([...rows, { key: Date.now(), grade: "", from: "", description: "" }])}>{t("exams.setup.addGrade")}</Button>
            </div>
          </FieldGroup>
        )}
        <SaveButtons pending={save.pending} onClose={onClose}>
          {now && (
            <Button isPending={save.pending} onPress={() => void save.run({}, other)}>
              {t(other === "inactive" ? "academics.deactivate" : "academics.activate")}
            </Button>
          )}
        </SaveButtons>
      </Form>
    </Dialog>
  );
}

function Areas({ schoolId, changes }: { schoolId: string; changes: boolean }) {
  const { t } = useTranslation();
  const query = useAreas(schoolId);
  const [editing, setEditing] = useState<ExamArea | "new" | null>(null);
  const now = editing === "new" ? null : editing;
  const save = useAction(
    async (v: Record<string, string>, status?: "active" | "inactive") => {
      if (now) {
        const params = { path: { area_id: now.id } };
        await send(api.PATCH("/co-scholastic-areas/{area_id}", { params, body: { version: now.version, ...(status ? { status } : { name: v.name }) } }));
      } else {
        const params = { path: { school_id: schoolId } };
        await send(api.POST("/schools/{school_id}/co-scholastic-areas", { params, body: { name: v.name ?? "" } }));
      }
    },
    { refresh: [EXAMS], success: t("exams.saved"), onDone: () => setEditing(null) },
  );
  const other = now?.status === "active" ? "inactive" : "active";
  return (
    <Section title={t("exams.setup.areas")}>
      <p className="hint">{t("exams.setup.areasHint")}</p>
      <Loaded query={query}>
        {(rows) => (
          <ul className="plain">
            {rows.map((a) => (
              <li key={a.id}>
                <span>
                  {a.name} {a.status === "inactive" && <Status value="inactive" />}
                </span>
                {changes && (
                  <Button aria-label={t("academics.editNamed", { name: a.name })} onPress={() => setEditing(a)}>
                    {t("common.edit")}
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
      </Loaded>
      {changes && (
        <div>
          <Button onPress={() => setEditing("new")}>{t("exams.setup.addArea")}</Button>
        </div>
      )}
      {editing && (
        <Dialog title={t(now ? "exams.setup.editArea" : "exams.setup.addArea")} onClose={() => setEditing(null)}>
          <Form error={save.error} onSubmit={(v) => void save.run(v)}>
            <TextField name="name" label={t("students.name")} defaultValue={now?.name} isRequired maxLength={200} autoFocus />
            <SaveButtons pending={save.pending} onClose={() => setEditing(null)}>
              {now && (
                <Button isPending={save.pending} onPress={() => void save.run({}, other)}>
                  {t(other === "inactive" ? "academics.deactivate" : "academics.activate")}
                </Button>
              )}
            </SaveButtons>
          </Form>
        </Dialog>
      )}
    </Section>
  );
}

function Settings({ schoolId }: { schoolId: string }) {
  const query = useExamData(["settings", schoolId], () =>
    send(api.GET("/schools/{school_id}/exam-settings", { params: { path: { school_id: schoolId } } })),
  );
  return <Loaded query={query}>{(now) => <SettingsForm key={now.version} now={now} />}</Loaded>;
}

const SHOWN = ["marks", "grades", "attendance", "areas", "remarks"] as const;

function SettingsForm({ now }: { now: ExamSettings }) {
  const { t } = useTranslation();
  const [ranks, setRanks] = useState(now.ranks);
  const save = useAction(
    (v: Record<string, string>) => {
      const on = (name: string) => v[name] === "on";
      return send(
        api.PATCH("/schools/{school_id}/exam-settings", {
          params: { path: { school_id: now.school_id } },
          body: {
            version: now.version,
            card: {
              marks: on("marks"),
              grades: on("grades"),
              attendance: on("attendance"),
              areas: on("areas"),
              remarks: on("remarks"),
              ranks: ranks && on("show_ranks"),
            },
            ranks,
            areas_required: on("areas_required"),
            remarks_required: on("remarks_required"),
          },
        }),
      );
    },
    { refresh: [EXAMS], success: t("exams.saved") },
  );
  return (
    <Section title={t("exams.setup.card")}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)} label={t("exams.setup.card")}>
        <FieldGroup legend={t("exams.setup.shows")} errorName="card">
          {SHOWN.map((name) => (
            <CheckField key={name} name={name} label={t(`exams.setup.shown.${name}`)} defaultSelected={now.card[name]} />
          ))}
        </FieldGroup>
        <FieldGroup legend={t("exams.setup.rules")} errorName="ranks" columns={false}>
          <div>
            <CheckField name="areas_required" label={t("exams.setup.areasRequired")} defaultSelected={now.areas_required} />
            <CheckField name="remarks_required" label={t("exams.setup.remarksRequired")} defaultSelected={now.remarks_required} />
            <CheckField label={t("exams.setup.ranks")} hint={t("exams.setup.ranksHint")} isSelected={ranks} onChange={setRanks} />
            {ranks && <CheckField name="show_ranks" label={t("exams.setup.ranksOnCard")} defaultSelected={now.card.ranks} />}
          </div>
        </FieldGroup>
        <p className="hint">{t("exams.setup.cardHint")}</p>
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("exams.setup.saveCard")}
          </Button>
        </div>
      </Form>
    </Section>
  );
}
