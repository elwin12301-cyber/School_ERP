import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import { type AcademicYear, api, type Exam, type ExamArea, type ExamPlan, type GradingScale, type PlanCopyResult, send, type YearClass } from "../../api/client";
import { useAction } from "../../app/actions";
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
  Notice,
  Page,
  Section,
  SelectField,
  TextField,
} from "../../components";
import { Loaded, useYear, useYearClasses, useYears } from "../academics/data";
import { EXAMS, inMarks, toMark, useAreas, useExamData, useExams, useScales } from "./data";

/** How one class is examined in one year. */
export function PlanPage() {
  const { id = "", classId = "" } = useParams();
  const year = useYear(id);
  return <Loaded query={year}>{(y) => <WithParts year={y} classId={classId} />}</Loaded>;
}

function WithParts({ year, classId }: { year: AcademicYear; classId: string }) {
  const { t } = useTranslation();
  const params = { path: { year_id: year.id, class_id: classId } };
  const plan = useExamData(["plan", year.id, classId], () =>
    send(api.GET("/academic-years/{year_id}/assessment-plans/{class_id}", { params })),
  );
  const exams = useExams(year.id);
  const classes = useYearClasses(year.id);
  const scales = useScales(year.school_id);
  const areas = useAreas(year.school_id);
  return (
    <Loaded query={plan}>
      {(p) => (
        <Page
          title={t("exams.plan.title", { name: p.class_name })}
          actions={<LinkButton to={`/exams/setup?school=${year.school_id}`}>{t("exams.setup.back")}</LinkButton>}
        >
          <p>{year.name}</p>
          <Loaded query={exams}>
            {(e) => (
              <Loaded query={classes}>
                {(c) => (
                  <Loaded query={scales}>
                    {(s) => (
                      <Loaded query={areas}>
                        {(a) => <Plan key={p.version} plan={p} year={year} exams={e} classes={c} scales={s} areas={a} />}
                      </Loaded>
                    )}
                  </Loaded>
                )}
              </Loaded>
            )}
          </Loaded>
        </Page>
      )}
    </Loaded>
  );
}

type PartRow = { key: string; id: string | null; name: string; maximum: string; pass: string };
type Parts = Record<string, PartRow[]>; // by subject
type Row = { used: boolean; weight: string; parts: Parts };
type Props = { plan: ExamPlan; year: AcademicYear; exams: Exam[]; classes: YearClass[]; scales: GradingScale[]; areas: ExamArea[] };

const newPart = (name: string, maximum = ""): PartRow => ({ key: crypto.randomUUID(), id: null, name, maximum, pass: "" });

/** 100 shared out evenly, as a start for a new plan. */
const evenly = (count: number, i: number) => Math.floor(100 / count) + (i === count - 1 ? 100 % count : 0);

function Plan({ plan, year, exams, classes, scales, areas }: Props) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const subjects = classes.find((c) => c.class_id === plan.class_id)?.subjects ?? [];
  const fresh = plan.version === 0;
  const [rows, setRows] = useState<Record<string, Row>>(() =>
    Object.fromEntries(
      exams.map((e, i) => {
        const now = plan.exams.find((x) => x.exam_id === e.id);
        const parts = subjects.map((s): [string, PartRow[]] => [
          s.id,
          fresh
            ? [newPart(t("exams.plan.theory"), "100")]
            : (now?.subjects.find((x) => x.class_subject_id === s.id)?.parts ?? []).map((p) => ({
                key: p.id ?? p.name,
                id: p.id ?? null,
                name: p.name,
                maximum: inMarks(p.maximum),
                pass: inMarks(p.pass_mark),
              })),
        ]);
        const weight = fresh ? evenly(exams.length, i) : (now?.weight ?? 0);
        return [e.id, { used: fresh || !!now, weight: String(weight), parts: Object.fromEntries(parts) }];
      }),
    ),
  );
  const [counted, setCounted] = useState<Record<string, boolean>>(() =>
    Object.fromEntries(
      subjects.map((s) => [s.id, plan.subjects.find((x) => x.class_subject_id === s.id)?.counted ?? s.requirement === "compulsory"]),
    ),
  );
  const [chosenAreas, setAreas] = useState<string[]>(plan.area_ids);
  const [copying, setCopying] = useState(false);
  const [sent, setSent] = useState<Record<string, string>>({});
  const changes = can("exam.settings", year.school_id) && year.status !== "closed";
  const used = exams.filter((e) => rows[e.id]?.used);
  const total = used.reduce((sum, e) => sum + Math.round(Number(rows[e.id]?.weight || 0) * 100), 0) / 100;

  const save = useAction(
    (v: Record<string, string>, seen?: number) =>
      send(
        api.PUT("/academic-years/{year_id}/assessment-plans/{class_id}", {
          params: { path: { year_id: plan.year_id, class_id: plan.class_id } },
          body: {
            version: plan.version,
            scale_id: v.scale_id ?? "",
            area_scale_id: v.area_scale_id || null,
            area_ids: chosenAreas,
            pass_percent: Number(v.pass_percent),
            decimals: Number(v.decimals),
            preview: false,
            ...(seen === undefined ? {} : { affected_seen: seen }),
            subjects: subjects.map((s) => ({ class_subject_id: s.id, counted: counted[s.id] ?? false })),
            exams: used.map((e) => ({
              exam_id: e.id,
              weight: Number(rows[e.id]?.weight || 0),
              subjects: subjects.flatMap((s) => {
                const parts = rows[e.id]?.parts[s.id] ?? [];
                if (!parts.length) return [];
                return [
                  {
                    class_subject_id: s.id,
                    parts: parts.map((p) => ({ id: p.id, name: p.name, maximum: toMark(p.maximum) ?? 0, pass_mark: p.pass.trim() ? toMark(p.pass) : null })),
                  },
                ];
              }),
            })),
          },
        }),
      ),
    { refresh: [EXAMS], success: t("exams.saved") },
  );
  const affected = save.error?.code === "marks_affected" ? Number(save.error.fields.count) : 0;

  const set = (exam: string, change: Partial<Row>) =>
    setRows((all) => ({ ...all, [exam]: { ...(all[exam] as Row), ...change } }));
  const setParts = (exam: string, subject: string, parts: PartRow[]) =>
    setRows((all) => {
      const row = all[exam] as Row;
      return { ...all, [exam]: { ...row, parts: { ...row.parts, [subject]: parts } } };
    });
  /** The same parts, keeping those that exist under the same name, because marks belong to them. */
  const like = (from: PartRow[], now: PartRow[]) =>
    from.map((p) => {
      const same = now.find((x) => x.name.trim().toLowerCase() === p.name.trim().toLowerCase());
      return { ...p, key: crypto.randomUUID(), id: same?.id ?? null };
    });

  const ready = { scales: scales.filter((s) => s.kind === "scholastic" && (s.status === "active" || s.id === plan.scale_id)) };
  if (!exams.length) return <EmptyState>{t("exams.setup.noExams")}</EmptyState>;
  if (!ready.scales.length) return <EmptyState>{t("exams.setup.noScales")}</EmptyState>;
  if (!subjects.length) return <EmptyState>{t("exams.plan.noSubjects")}</EmptyState>;
  const areaScales = scales.filter((s) => s.kind === "co_scholastic" && (s.status === "active" || s.id === plan.area_scale_id));
  return (
    <>
      {plan.published && <Notice>{t("exams.plan.published")}</Notice>}
      {!changes && <Notice>{t("exams.plan.readOnly")}</Notice>}
      <Form
        label={t("exams.plan.title", { name: plan.class_name })}
        error={affected ? null : save.error}
        onSubmit={(v) => {
          setSent(v);
          void save.run(v);
        }}
      >
        <fieldset disabled={!changes} className="plan">
          <Section title={t("exams.plan.rules")}>
            <SelectField
              name="scale_id"
              label={t("exams.plan.scale")}
              defaultValue={plan.scale_id ?? ready.scales[0]?.id}
              options={ready.scales.map((s) => ({ value: s.id, label: s.name }))}
            />
            <div className="row">
              <TextField
                name="pass_percent"
                label={t("exams.plan.pass")}
                defaultValue={String(plan.pass_percent)}
                isRequired
                inputMode="decimal"
                pattern="[0-9]{1,3}(\.[0-9]{1,2})?"
                suffix="%"
              />
              <SelectField
                name="decimals"
                label={t("exams.plan.decimals")}
                defaultValue={String(plan.decimals)}
                options={[0, 1, 2].map((n) => ({ value: String(n), label: t(`exams.plan.rounded.${n as 0}`) }))}
              />
            </div>
            <FieldGroup legend={t("exams.plan.counted")} errorName="subjects">
              {subjects.map((s) => (
                <CheckField
                  key={s.id}
                  label={s.name}
                  isSelected={counted[s.id] ?? false}
                  isDisabled={!changes}
                  onChange={(on) => setCounted({ ...counted, [s.id]: on })}
                />
              ))}
            </FieldGroup>
            {areas.some((a) => a.status === "active" || chosenAreas.includes(a.id)) && (
              <>
                <FieldGroup legend={t("exams.setup.areas")} errorName="area_ids" optional>
                  {areas
                    .filter((a) => a.status === "active" || plan.area_ids.includes(a.id))
                    .map((a) => (
                      <CheckField
                        key={a.id}
                        label={a.name}
                        isSelected={chosenAreas.includes(a.id)}
                        isDisabled={!changes}
                        onChange={(on) => setAreas(on ? [...chosenAreas, a.id] : chosenAreas.filter((x) => x !== a.id))}
                      />
                    ))}
                </FieldGroup>
                {chosenAreas.length > 0 && (
                  <SelectField
                    name="area_scale_id"
                    label={t("exams.plan.areaScale")}
                    hint={areaScales.length ? undefined : t("exams.plan.noAreaScale")}
                    defaultValue={plan.area_scale_id ?? areaScales[0]?.id}
                    options={areaScales.map((s) => ({ value: s.id, label: s.name }))}
                  />
                )}
              </>
            )}
          </Section>
          {exams.map((e) => {
            const row = rows[e.id];
            if (!row) return null;
            const term = plan.term_weights.find((w) => w.exam_id === e.id);
            const other = used.find((x) => x.id !== e.id);
            return (
              <Section key={e.id} title={e.name}>
                <CheckField label={t("exams.plan.uses")} isSelected={row.used} isDisabled={!changes} onChange={(on) => set(e.id, { used: on })} />
                {row.used && (
                  <>
                    <TextField
                      label={t("exams.plan.weightOf", { name: e.name })}
                      hint={term && t("exams.plan.inTerm", { percent: term.percent, term: year.terms.find((x) => x.id === term.term_id)?.name })}
                      value={row.weight}
                      onChange={(weight) => set(e.id, { weight })}
                      isRequired
                      inputMode="decimal"
                      pattern="[0-9]{1,3}(\.[0-9]{1,2})?"
                      suffix="%"
                    />
                    {changes && other && (
                      <div>
                        <Button
                          kind="quiet"
                          onPress={() =>
                            set(e.id, {
                              parts: Object.fromEntries(subjects.map((s) => [s.id, like(rows[other.id]?.parts[s.id] ?? [], row.parts[s.id] ?? [])])),
                            })
                          }
                        >
                          {t("exams.plan.sameAs", { name: other.name })}
                        </Button>
                      </div>
                    )}
                    {subjects.map((s, i) => (
                      <SubjectParts
                        key={s.id}
                        name={s.name}
                        exam={e.name}
                        parts={row.parts[s.id] ?? []}
                        changes={changes}
                        onChange={(parts) => setParts(e.id, s.id, parts)}
                        onEverywhere={
                          i === 0 && subjects.length > 1
                            ? () =>
                                set(e.id, {
                                  parts: Object.fromEntries(subjects.map((x) => [x.id, x.id === s.id ? (row.parts[s.id] ?? []) : like(row.parts[s.id] ?? [], row.parts[x.id] ?? [])])),
                                })
                            : undefined
                        }
                      />
                    ))}
                  </>
                )}
              </Section>
            );
          })}
        </fieldset>
        {changes && (
          <div className="savebar">
            <p role="status">{t(total === 100 ? "exams.plan.total" : "exams.plan.totalWrong", { total })}</p>
            <div className="actions">
              <Button type="submit" kind="primary" isPending={save.pending}>
                {t("exams.plan.save")}
              </Button>
              {!fresh && <Button onPress={() => setCopying(true)}>{t("exams.plan.copy")}</Button>}
            </div>
          </div>
        )}
      </Form>
      {affected > 0 && (
        <ConfirmDialog
          title={t("exams.plan.affectedTitle")}
          action={t("exams.plan.saveAnyway")}
          pending={save.pending}
          error={null}
          onConfirm={() => void save.run(sent, affected)}
          onClose={save.clear}
        >
          <p>{t("exams.plan.affected", { count: affected })}</p>
        </ConfirmDialog>
      )}
      {copying && <Copy plan={plan} year={year} onClose={() => setCopying(false)} />}
    </>
  );
}

type PartsProps = {
  name: string;
  exam: string;
  parts: PartRow[];
  changes: boolean;
  onChange: (parts: PartRow[]) => void;
  onEverywhere?: () => void;
};

function SubjectParts({ name, exam, parts, changes, onChange, onEverywhere }: PartsProps) {
  const { t } = useTranslation();
  const set = (i: number, change: Partial<PartRow>) => onChange(parts.map((p, n) => (n === i ? { ...p, ...change } : p)));
  const mark = (value: string) => (value.trim() && toMark(value) === null ? t("exams.sheet.unreadable") : null);
  return (
    <fieldset className="parts" aria-label={t("exams.plan.subjectIn", { subject: name, exam })}>
      <legend>{name}</legend>
      {!parts.length && <p className="hint">{t("exams.plan.notExamined")}</p>}
      {parts.map((p, i) => (
        <div key={p.key} className="part">
          <TextField label={t("exams.plan.part")} value={p.name} onChange={(v) => set(i, { name: v })} isRequired maxLength={200} />
          <TextField label={t("exams.plan.maximum")} value={p.maximum} onChange={(v) => set(i, { maximum: v })} isRequired inputMode="decimal" validate={mark} maxLength={7} />
          <TextField label={t("exams.plan.passMark")} value={p.pass} onChange={(v) => set(i, { pass: v })} inputMode="decimal" validate={mark} maxLength={7} />
          {changes && (
            <Button kind="quiet" aria-label={t("exams.plan.removePart", { part: p.name, subject: name })} onPress={() => onChange(parts.filter((_, n) => n !== i))}>
              {t("common.remove")}
            </Button>
          )}
        </div>
      ))}
      {changes && (
        <div className="actions">
          <Button
            kind="quiet"
            aria-label={t("exams.plan.addPartTo", { subject: name })}
            onPress={() => onChange([...parts, newPart(parts.length ? t("exams.plan.practical") : t("exams.plan.theory"))])}
          >
            {t("exams.plan.addPart")}
          </Button>
          {onEverywhere && (
            <Button kind="quiet" onPress={onEverywhere}>
              {t("exams.plan.everywhere")}
            </Button>
          )}
        </div>
      )}
    </fieldset>
  );
}

function Copy({ plan, year, onClose }: { plan: ExamPlan; year: AcademicYear; onClose: () => void }) {
  const { t } = useTranslation();
  const years = useYears(year.school_id);
  const open = (years.data ?? []).filter((y) => y.status !== "closed");
  const [to, setTo] = useState(year.id);
  const classes = useYearClasses(to);
  const exams = useExams(to);
  const [chosen, setChosen] = useState<string[]>([]);
  const [shown, setShown] = useState<PlanCopyResult | null>(null);
  const copy = useAction(
    (preview: boolean) =>
      send(
        api.POST("/academic-years/{year_id}/assessment-plans/{class_id}/copy", {
          params: { path: { year_id: plan.year_id, class_id: plan.class_id } },
          body: { to_year_id: to, to_class_ids: chosen, preview },
        }),
      ),
    { refresh: [EXAMS], onDone: (result) => (result.saved ? onClose() : setShown(result)) },
  );
  const usable = (classes.data ?? []).filter((c) => c.subjects.length && !(to === year.id && c.class_id === plan.class_id));
  return (
    <Dialog title={t("exams.plan.copy")} onClose={onClose}>
      <Form error={copy.error} onSubmit={() => void copy.run(!shown)}>
        {shown ? (
          <>
            {shown.left_out.length > 0 && (
              <Notice>
                <p>{t("exams.plan.leftOut", { names: shown.left_out.join(", ") })}</p>
              </Notice>
            )}
            {!shown.plans.length && <Notice kind="error">{t("exams.plan.notPossible")}</Notice>}
            <p>{t("exams.plan.copyTo", { names: usable.filter((c) => chosen.includes(c.class_id)).map((c) => c.name).join(", ") })}</p>
            {/* Every class gets the same exams, so the first shows them all. */}
            <ul className="plain">
              {shown.plans[0]?.exams.map((e) => (
                <li key={e.exam_id}>
                  <span>{exams.data?.find((x) => x.id === e.exam_id)?.name}</span>
                  <span>{t("exams.percent", { value: e.weight })}</span>
                </li>
              ))}
            </ul>
          </>
        ) : (
          <>
            {open.length > 1 && (
              <SelectField
                label={t("academics.year")}
                value={to}
                onChange={(e) => {
                  setTo(e.target.value);
                  setChosen([]);
                }}
                options={open.map((y) => ({ value: y.id, label: y.name }))}
              />
            )}
            {usable.length ? (
              <FieldGroup legend={t("exams.plan.toClasses")} errorName="to_class_ids">
                {usable.map((c) => (
                  <CheckField
                    key={c.class_id}
                    label={c.name}
                    isSelected={chosen.includes(c.class_id)}
                    onChange={(on) => setChosen(on ? [...chosen, c.class_id] : chosen.filter((x) => x !== c.class_id))}
                  />
                ))}
              </FieldGroup>
            ) : (
              <EmptyState>{t("exams.plan.noOthers")}</EmptyState>
            )}
          </>
        )}
        <div className="actions">
          <Button type="submit" kind="primary" isPending={copy.pending} isDisabled={!chosen.length || shown?.plans.length === 0}>
            {t(shown ? "exams.plan.copyNow" : "fees.setup.check")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
