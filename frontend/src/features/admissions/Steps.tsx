import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type AdmissionStep, type ApplicationLine, api, type StepResult, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, CheckField, Dialog, EmptyState, Form, Section, SelectField, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { ADMISSIONS, useAdmissionData } from "./data";

type Props = { schoolId: string; campusId: string; classId: string };

/** Tests and interviews of a class. Only classes above 8 ever have this (FR-024). */
export function Steps({ schoolId, campusId, classId }: Props) {
  const { t } = useTranslation();
  const dates = useDates();
  const { can } = usePermissions();
  const params = { path: { round_class_id: classId } };
  const steps = useAdmissionData(["steps", classId], () => send(api.GET("/admission-classes/{round_class_id}/steps", { params })));
  const [editing, setEditing] = useState<AdmissionStep | "new" | null>(null);
  const [giving, setGiving] = useState<AdmissionStep | null>(null);
  const [results, setResults] = useState<AdmissionStep | null>(null);
  const plans = can("admission.handle", schoolId, campusId);
  const marks = can("admission.result", schoolId, campusId);
  const named = (s: AdmissionStep) => `${t(`admissions.steps.kinds.${s.kind}`)}, ${dates.date(s.on)}, ${s.starts_at}`;
  return (
    <Section title={t("admissions.steps.title")}>
      <Loaded query={steps}>
        {(list) =>
          list.length ? (
            <ul className="plain">
              {list.map((s) => (
                <li key={s.id}>
                  <span>
                    {named(s)}
                    <span className="hint">
                      {s.place}. {t("admissions.steps.given", { given: s.given, places: s.places })}
                    </span>
                  </span>
                  <span className="actions">
                    {plans && (
                      <>
                        <Button aria-label={t("admissions.steps.giveNamed", { name: named(s) })} onPress={() => setGiving(s)}>
                          {t("admissions.steps.give")}
                        </Button>
                        <Button aria-label={t("academics.editNamed", { name: named(s) })} onPress={() => setEditing(s)}>
                          {t("admissions.steps.edit")}
                        </Button>
                      </>
                    )}
                    {marks && (
                      <Button aria-label={t("admissions.steps.resultsNamed", { name: named(s) })} onPress={() => setResults(s)}>
                        {t("admissions.steps.results")}
                      </Button>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState>{t("admissions.steps.none")}</EmptyState>
          )
        }
      </Loaded>
      {plans && (
        <div>
          <Button onPress={() => setEditing("new")}>{t("admissions.steps.add")}</Button>
        </div>
      )}
      {editing && <StepForm classId={classId} now={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}
      {giving && <Give schoolId={schoolId} classId={classId} step={giving} onClose={() => setGiving(null)} />}
      {results && <Results step={results} title={named(results)} onClose={() => setResults(null)} />}
    </Section>
  );
}

function StepForm({ classId, now, onClose }: { classId: string; now: AdmissionStep | null; onClose: () => void }) {
  const { t } = useTranslation();
  const save = useAction(
    (v: Record<string, string>) => {
      const body = {
        id: now?.id ?? null,
        version: now?.version ?? 0,
        kind: (v.kind ?? "test") as "test" | "interview",
        on: v.on ?? "",
        starts_at: (v.starts_at ?? "").slice(0, 5),
        place: v.place ?? "",
        bring: v.bring?.trim() || null,
        places: Number(v.places),
      };
      return send(api.PUT("/admission-classes/{round_class_id}/steps", { params: { path: { round_class_id: classId } }, body }));
    },
    { refresh: [ADMISSIONS], success: t("admissions.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t(now ? "admissions.steps.change" : "admissions.steps.add")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <SelectField
          name="kind"
          label={t("admissions.steps.kind")}
          defaultValue={now?.kind}
          options={(["test", "interview"] as const).map((k) => ({ value: k, label: t(`admissions.steps.kinds.${k}`) }))}
        />
        <TextField name="on" type="date" label={t("admissions.steps.on")} defaultValue={now?.on} isRequired />
        <TextField name="starts_at" type="time" label={t("admissions.steps.startsAt")} defaultValue={now?.starts_at} isRequired />
        <TextField name="place" label={t("admissions.steps.place")} defaultValue={now?.place} isRequired maxLength={200} />
        <TextField name="bring" label={t("admissions.steps.bring")} defaultValue={now?.bring ?? ""} maxLength={200} />
        <TextField name="places" label={t("admissions.steps.places")} defaultValue={now ? String(now.places) : ""} isRequired inputMode="numeric" pattern="[0-9]{1,4}" />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("admissions.save")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function Give({ schoolId, classId, step, onClose }: { schoolId: string; classId: string; step: AdmissionStep; onClose: () => void }) {
  const { t } = useTranslation();
  const [picked, setPicked] = useState<string[]>([]);
  const list = useAdmissionData(["candidates", classId], () =>
    send(
      api.GET("/admissions/schools/{school_id}/applications", {
        params: { path: { school_id: schoolId }, query: { round_class_id: classId } },
      }),
    ),
  );
  const give = useAction(
    () => send(api.POST("/admission-steps/{step_id}/places", { params: { path: { step_id: step.id } }, body: { application_ids: picked } })),
    { refresh: [ADMISSIONS], success: t("admissions.saved"), onDone: onClose },
  );
  const candidate = (r: ApplicationLine) => r.state === "received" || r.state === "waiting_list";
  return (
    <Dialog title={t("admissions.steps.give")} onClose={onClose}>
      <Form error={give.error} onSubmit={() => void give.run()}>
        <Loaded query={list}>
          {(page) =>
            page.items.some(candidate) ? (
              page.items.filter(candidate).map((r) => (
                <CheckField
                  key={r.id}
                  label={`${r.full_name}, ${r.number}`}
                  isSelected={picked.includes(r.id)}
                  onChange={(on) => setPicked(on ? [...picked, r.id] : picked.filter((p) => p !== r.id))}
                />
              ))
            ) : (
              <EmptyState>{t("admissions.places.nobody")}</EmptyState>
            )
          }
        </Loaded>
        <div className="actions">
          <Button type="submit" kind="primary" isPending={give.pending} isDisabled={!picked.length}>
            {t("admissions.save")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function Results({ step, title, onClose }: { step: AdmissionStep; title: string; onClose: () => void }) {
  const { t } = useTranslation();
  const list = useAdmissionData(["results", step.id], () =>
    send(api.GET("/admission-steps/{step_id}/results", { params: { path: { step_id: step.id } } })),
  );
  return (
    <Dialog title={title} onClose={onClose}>
      <Loaded query={list}>
        {(rows) =>
          rows.length ? (
            rows.map((r) => <OneResult key={`${r.application_id}-${r.version}`} stepId={step.id} now={r} />)
          ) : (
            <EmptyState>{t("admissions.places.nobody")}</EmptyState>
          )
        }
      </Loaded>
      <div className="actions">
        <Button onPress={onClose}>{t("common.close")}</Button>
      </div>
    </Dialog>
  );
}

function OneResult({ stepId, now }: { stepId: string; now: StepResult }) {
  const { t } = useTranslation();
  const [absent, setAbsent] = useState(now.absent);
  // A result that was saved once has a version above 1, and a change of it needs a reason.
  const recorded = now.version > 1;
  const save = useAction(
    (v: Record<string, string>) => {
      const params = { path: { step_id: stepId, application_id: now.application_id } };
      const body = {
        version: now.version,
        absent,
        marks: absent || !v.marks ? null : Math.round(Number(v.marks) * 100),
        remark: v.remark?.trim() || null,
        reason: v.reason?.trim() || undefined,
      };
      return send(api.PUT("/admission-steps/{step_id}/results/{application_id}", { params, body }));
    },
    { refresh: [ADMISSIONS], success: t("admissions.saved") },
  );
  const name = `${now.full_name}, ${now.number}`;
  return (
    <Form error={save.error} onSubmit={(v) => void save.run(v)} label={name}>
      <h3>{name}</h3>
      <CheckField label={t("admissions.steps.absent")} isSelected={absent} onChange={setAbsent} />
      {!absent && (
        <TextField
          name="marks"
          label={t("admissions.steps.marks")}
          defaultValue={now.marks === null ? "" : String(now.marks / 100)}
          inputMode="decimal"
          pattern="[0-9]{1,4}(\.[0-9]{1,2})?"
        />
      )}
      <TextField name="remark" label={t("admissions.steps.remark")} defaultValue={now.remark ?? ""} maxLength={500} />
      {recorded && <TextField name="reason" label={t("common.reason")} isRequired minLength={3} maxLength={500} />}
      <div className="actions">
        <Button type="submit" aria-label={t("admissions.steps.saveNamed", { name: now.full_name })} isPending={save.pending}>
          {t("admissions.save")}
        </Button>
      </div>
    </Form>
  );
}
