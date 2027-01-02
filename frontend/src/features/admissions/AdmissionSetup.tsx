import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type AdmissionRound, type AdmissionSettings, api, type RoundClass, type School, send } from "../../api/client";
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
import { inRupees, MoneyField, toPaise, useMoney } from "../fees/data";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { ADMISSIONS, DOCUMENTS, useNotice, useRounds, useSettings } from "./data";

export function AdmissionSetup() {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const found = useStudentSchools("admission.view");
  const school = found.school;
  const settings = useSettings(school?.id);
  if (found.query.isPending) return <Loading />;
  if (!school) return <NotFound />;
  const setsUp = can("admission.setup", school.id) && school.status === "active";
  return (
    <Page title={t("admissions.title")}>
      <SchoolChoice found={found} />
      <Loaded query={settings}>
        {(now) => (
          <>
            {now.enabled ? (
              <>
                <Rounds school={school} />
                <PrivacyNotice schoolId={school.id} changes={setsUp} />
              </>
            ) : (
              <Notice>{t(setsUp ? "admissions.off" : "admissions.offNoRight")}</Notice>
            )}
            {setsUp && <Settings key={`${school.id}-${now.version}`} schoolId={school.id} now={now} />}
          </>
        )}
      </Loaded>
    </Page>
  );
}

function SaveButtons({ pending, onClose, waiting }: { pending: boolean; onClose: () => void; waiting?: boolean }) {
  const { t } = useTranslation();
  return (
    <div className="actions">
      <Button type="submit" kind="primary" isPending={pending} isDisabled={waiting}>
        {t("admissions.save")}
      </Button>
      <Button onPress={onClose}>{t("common.cancel")}</Button>
    </div>
  );
}

function Settings({ schoolId, now }: { schoolId: string; now: AdmissionSettings }) {
  const { t } = useTranslation();
  const [enabled, setEnabled] = useState(now.enabled);
  const [enquiries, setEnquiries] = useState(now.enquiry_form);
  const save = useAction(
    async (v: Record<string, string>) => {
      const body = {
        version: now.version,
        enabled,
        enquiry_form: enquiries,
        offer_days: Number(v.offer_days),
        keep_months: Number(v.keep_months),
        number_prefix: v.number_prefix ?? "",
      };
      await send(api.PATCH("/admissions/schools/{school_id}/settings", { params: { path: { school_id: schoolId } }, body }));
    },
    { refresh: [ADMISSIONS], success: t("admissions.saved") },
  );
  const number = (name: "offer_days" | "keep_months", most: number) => (
    <TextField
      name={name}
      label={t(`admissions.settings.${name}`)}
      hint={t(`admissions.settings.${name}_hint`)}
      defaultValue={String(now[name])}
      isRequired
      inputMode="numeric"
      pattern="[0-9]{1,2}"
      validate={(value) => (Number(value) >= 1 && Number(value) <= most ? null : t("admissions.between", { least: 1, most }))}
    />
  );
  return (
    <Section title={t("admissions.settings.title")}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)} label={t("admissions.settings.title")}>
        <CheckField label={t("admissions.settings.enabled")} hint={t("admissions.settings.enabled_hint")} isSelected={enabled} onChange={setEnabled} />
        <CheckField label={t("admissions.settings.enquiryForm")} isSelected={enquiries} onChange={setEnquiries} />
        {number("offer_days", 90)}
        {number("keep_months", 24)}
        <TextField
          name="number_prefix"
          label={t("admissions.settings.number_prefix")}
          hint={t("admissions.settings.number_prefix_hint")}
          defaultValue={now.number_prefix}
          isRequired
          maxLength={20}
        />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("admissions.save")}
          </Button>
        </div>
      </Form>
    </Section>
  );
}

function PrivacyNotice({ schoolId, changes }: { schoolId: string; changes: boolean }) {
  const { t } = useTranslation();
  const dates = useDates();
  const query = useNotice(schoolId);
  const [writing, setWriting] = useState(false);
  const [text, setText] = useState("");
  const save = useAction(
    async (number: number) => {
      const params = { path: { school_id: schoolId } };
      await send(api.PUT("/admissions/schools/{school_id}/notice", { params, body: { number, text } }));
    },
    { refresh: [ADMISSIONS], success: t("admissions.saved"), onDone: () => setWriting(false) },
  );
  return (
    <Section title={t("admissions.notice.title")}>
      <p className="hint">{t("admissions.notice.hint")}</p>
      <Loaded query={query}>
        {(notice) => (
          <>
            {notice.number ? (
              <>
                <p className="prewrap">{notice.text}</p>
                <p className="hint">{t("admissions.notice.version", { number: notice.number, on: dates.date(notice.written_at ?? "") })}</p>
              </>
            ) : (
              <EmptyState>{t("admissions.notice.none")}</EmptyState>
            )}
            {changes && (
              <div>
                <Button
                  onPress={() => {
                    setText(notice.text);
                    save.clear();
                    setWriting(true);
                  }}
                >
                  {t(notice.number ? "admissions.notice.change" : "admissions.notice.write")}
                </Button>
              </div>
            )}
            {writing && (
              <Dialog title={t("admissions.notice.title")} onClose={() => setWriting(false)}>
                <Form error={save.error} onSubmit={() => void save.run(notice.number)}>
                  <div className="field">
                    <label htmlFor="notice-text">{t("admissions.notice.text")}</label>
                    <textarea id="notice-text" rows={10} value={text} onChange={(e) => setText(e.target.value)} required minLength={20} maxLength={20000} />
                  </div>
                  <SaveButtons pending={save.pending} onClose={() => setWriting(false)} />
                </Form>
              </Dialog>
            )}
          </>
        )}
      </Loaded>
    </Section>
  );
}

function Rounds({ school }: { school: School }) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const query = useRounds(school.id);
  const [adding, setAdding] = useState(false);
  const campuses = school.campuses.filter((c) => c.status === "active" && school.status === "active" && can("admission.setup", school.id, c.id));
  return (
    <Section title={t("admissions.rounds.title")}>
      <Loaded query={query}>
        {(rows) => (
          <>
            {!rows.length && <EmptyState>{t("admissions.rounds.none")}</EmptyState>}
            {rows.map((r) => (
              <Round key={r.id} school={school} round={r} changes={campuses.some((c) => c.id === r.campus_id)} />
            ))}
          </>
        )}
      </Loaded>
      {campuses.length > 0 && (
        <div>
          <Button kind="primary" onPress={() => setAdding(true)}>
            {t("admissions.rounds.add")}
          </Button>
        </div>
      )}
      {adding && <RoundForm school={school} campuses={campuses} now={null} onClose={() => setAdding(false)} />}
    </Section>
  );
}

function Round({ school, round, changes }: { school: School; round: AdmissionRound; changes: boolean }) {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const [dialog, setDialog] = useState<"edit" | "status" | "delete" | "add" | null>(null);
  const [editing, setEditing] = useState<RoundClass | null>(null);
  const [removing, setRemoving] = useState<RoundClass | null>(null);
  const close = () => setDialog(null);
  const params = { path: { round_id: round.id } };
  const opening = round.status !== "open";
  const move = useAction(
    async () => {
      const body = { version: round.version, status: opening ? ("open" as const) : ("closed" as const) };
      await send(api.PATCH("/admission-rounds/{round_id}", { params, body }));
    },
    { refresh: [ADMISSIONS], success: t("admissions.saved"), onDone: close },
  );
  const drop = useAction(() => send(api.DELETE("/admission-rounds/{round_id}", { params })), {
    refresh: [ADMISSIONS],
    success: t("admissions.rounds.deleted"),
    onDone: close,
  });
  const remove = useAction(
    (round_class_id: string) => send(api.DELETE("/admission-classes/{round_class_id}", { params: { path: { round_class_id } } })),
    { refresh: [ADMISSIONS], success: t("admissions.saved"), onDone: () => setRemoving(null) },
  );
  const statusAction = t(opening ? "admissions.rounds.open" : "admissions.rounds.close");
  const campus = school.campuses.find((c) => c.id === round.campus_id)?.name;
  return (
    <article className="round" aria-label={round.name}>
      <h3>
        {round.name} <Status value={round.status} />
      </h3>
      <p className="hint">{[campus, dates.range(round.opens_on, round.closes_on)].filter(Boolean).join(", ")}</p>
      {!round.classes.length && <EmptyState>{t("admissions.classes.none")}</EmptyState>}
      <ul className="plain">
        {round.classes.map((c) => (
          <li key={c.id}>
            <span>
              {c.class_name}
              <span className="hint">
                {[
                  t("admissions.classes.seatCount", { count: c.seats }),
                  c.application_fee ? t("admissions.classes.applicationFeeOf", { amount: money(c.application_fee) }) : null,
                  c.admission_fee ? t("admissions.classes.admissionFeeOf", { amount: money(c.admission_fee) }) : null,
                  c.documents?.length ? t("admissions.classes.documentCount", { count: c.documents.length }) : null,
                  c.young ? t("admissions.classes.noTest") : null,
                ]
                  .filter(Boolean)
                  .join(", ")}
              </span>
            </span>
            {changes && (
              <span className="actions">
                <Button aria-label={t("academics.editNamed", { name: c.class_name })} onPress={() => setEditing(c)}>
                  {t("common.edit")}
                </Button>
                <Button kind="quiet" aria-label={t("admissions.classes.removeNamed", { name: c.class_name })} onPress={() => setRemoving(c)}>
                  {t("common.remove")}
                </Button>
              </span>
            )}
          </li>
        ))}
      </ul>
      {changes && (
        <div className="actions">
          <Button aria-label={t("admissions.classes.addTo", { name: round.name })} onPress={() => setDialog("add")}>
            {t("admissions.classes.add")}
          </Button>
          <Button aria-label={t("admissions.rounds.editNamed", { name: round.name })} onPress={() => setDialog("edit")}>
            {t("admissions.rounds.edit")}
          </Button>
          <Button
            onPress={() => {
              move.clear();
              setDialog("status");
            }}
          >
            {statusAction}
          </Button>
          {round.status === "draft" && (
            <Button
              kind="quiet"
              onPress={() => {
                drop.clear();
                setDialog("delete");
              }}
            >
              {t("admissions.rounds.delete")}
            </Button>
          )}
        </div>
      )}
      {dialog === "edit" && <RoundForm school={school} campuses={school.campuses} now={round} onClose={close} />}
      {dialog === "add" && <ClassForm round={round} now={null} onClose={close} />}
      {editing && <ClassForm round={round} now={editing} onClose={() => setEditing(null)} />}
      {dialog === "status" && (
        <ConfirmDialog
          title={t(opening ? "admissions.rounds.openNamed" : "admissions.rounds.closeNamed", { name: round.name })}
          action={statusAction}
          pending={move.pending}
          error={move.error}
          onConfirm={() => void move.run()}
          onClose={close}
        >
          <p>{t(opening ? "admissions.rounds.openHint" : "admissions.rounds.closeHint")}</p>
        </ConfirmDialog>
      )}
      {dialog === "delete" && (
        <ConfirmDialog
          title={t("admissions.rounds.deleteNamed", { name: round.name })}
          action={t("common.remove")}
          danger
          pending={drop.pending}
          error={drop.error}
          onConfirm={() => void drop.run()}
          onClose={close}
        >
          <p>{t("admissions.rounds.deleteHint")}</p>
        </ConfirmDialog>
      )}
      {removing && (
        <ConfirmDialog
          title={t("admissions.classes.removeNamed", { name: removing.class_name })}
          action={t("common.remove")}
          danger
          pending={remove.pending}
          error={remove.error}
          onConfirm={() => void remove.run(removing.id)}
          onClose={() => setRemoving(null)}
        >
          <p>{t("admissions.classes.removeHint")}</p>
        </ConfirmDialog>
      )}
    </article>
  );
}

function RoundForm({ school, campuses, now, onClose }: { school: School; campuses: School["campuses"]; now: AdmissionRound | null; onClose: () => void }) {
  const { t } = useTranslation();
  const years = useYears(school.id);
  const open = (years.data ?? []).filter((y) => y.status !== "closed");
  const save = useAction(
    async (v: Record<string, string>) => {
      const body = { name: v.name ?? "", opens_on: v.opens_on ?? "", closes_on: v.closes_on ?? "" };
      if (now) {
        const params = { path: { round_id: now.id } };
        await send(api.PATCH("/admission-rounds/{round_id}", { params, body: { ...body, version: now.version } }));
      } else {
        const params = { path: { school_id: school.id } };
        const place = { campus_id: v.campus_id ?? "", year_id: v.year_id ?? "" };
        await send(api.POST("/admissions/schools/{school_id}/rounds", { params, body: { ...body, ...place } }));
      }
    },
    { refresh: [ADMISSIONS], success: t("admissions.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t(now ? "admissions.rounds.edit" : "admissions.rounds.add")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <TextField name="name" label={t("students.name")} hint={t("admissions.rounds.nameHint")} defaultValue={now?.name} isRequired maxLength={200} autoFocus />
        {!now && (
          <>
            <SelectField name="campus_id" label={t("admissions.rounds.campus")} options={campuses.map((c) => ({ value: c.id, label: c.name }))} />
            <SelectField
              key={open.length}
              name="year_id"
              label={t("admissions.rounds.year")}
              defaultValue={usualYear(open)?.id}
              options={open.map((y) => ({ value: y.id, label: y.name }))}
            />
          </>
        )}
        <TextField name="opens_on" type="date" label={t("admissions.rounds.opensOn")} defaultValue={now?.opens_on} isRequired />
        <TextField name="closes_on" type="date" label={t("admissions.rounds.closesOn")} defaultValue={now?.closes_on} isRequired />
        <SaveButtons pending={save.pending} onClose={onClose} />
      </Form>
    </Dialog>
  );
}

const months = (years: string | undefined, extra: string | undefined) =>
  years || extra ? Number(years || 0) * 12 + Number(extra || 0) : null;

function ClassForm({ round, now, onClose }: { round: AdmissionRound; now: RoundClass | null; onClose: () => void }) {
  const { t } = useTranslation();
  const classes = useYearClasses(round.year_id);
  const name = useClassName(classes.data ?? []);
  const free = (classes.data ?? []).filter((c) => now?.class_id === c.class_id || !round.classes.some((x) => x.class_id === c.class_id));
  const [young, setYoung] = useState(now ? (now.young ? "yes" : "no") : "");
  const [documents, setDocuments] = useState<string[]>(now?.documents ?? []);
  const [required, setRequired] = useState(now?.application_fee_required ?? false);
  const [steps, setSteps] = useState(now?.steps_on ?? false);
  const save = useAction(
    async (v: Record<string, string>) => {
      const params = { path: { round_id: round.id } };
      const fee = (field: "application_fee" | "admission_fee") => toPaise(v[field]);
      const body = {
        version: now?.version ?? 0,
        class_id: now?.class_id ?? v.class_id ?? "",
        seats: Number(v.seats),
        young: young === "yes",
        steps_on: young === "no" && steps,
        reference_date: v.reference_date || null,
        min_age_months: months(v.min_years, v.min_months),
        max_age_months: months(v.max_years, v.max_months),
        previous_class: v.previous_class?.trim() || null,
        documents: DOCUMENTS.filter((d) => documents.includes(d)),
        application_fee: fee("application_fee"),
        application_fee_name: fee("application_fee") ? t("admissions.classes.applicationFee") : null,
        application_fee_required: required && fee("application_fee") !== null,
        admission_fee: fee("admission_fee"),
        admission_fee_name: fee("admission_fee") ? t("admissions.classes.admissionFee") : null,
      };
      await send(api.PUT("/admission-rounds/{round_id}/classes", { params, body }));
    },
    { refresh: [ADMISSIONS], success: t("admissions.saved"), onDone: onClose },
  );
  const age = (bound: "min" | "max", total: number | null | undefined) => (
    <FieldGroup legend={t(`admissions.classes.${bound}Age`)} errorName={`${bound}_age_months`} optional>
      {(["years", "months"] as const).map((unit) => (
        <TextField
          key={unit}
          name={`${bound}_${unit}`}
          label={t(`admissions.classes.${unit}`)}
          defaultValue={total === null || total === undefined ? "" : String(unit === "years" ? Math.floor(total / 12) : total % 12)}
          inputMode="numeric"
          pattern="[0-9]{1,2}"
        />
      ))}
    </FieldGroup>
  );
  return (
    <Dialog title={now ? t("academics.editNamed", { name: now.class_name }) : t("admissions.classes.addTo", { name: round.name })} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        {!now && (
          <SelectField
            key={free.length}
            name="class_id"
            label={t("admissions.classes.class")}
            options={free.map((c) => ({ value: c.class_id, label: name(c) }))}
          />
        )}
        <TextField name="seats" label={t("admissions.classes.seats")} defaultValue={now ? String(now.seats) : ""} isRequired inputMode="numeric" pattern="[0-9]{1,5}" />
        <SelectField
          label={t("admissions.classes.young")}
          hint={t("admissions.classes.youngHint")}
          value={young}
          required
          errorName="young"
          onChange={(e) => setYoung(e.target.value)}
          options={[
            { value: "", label: t("admissions.classes.choose") },
            { value: "yes", label: t("admissions.classes.yes") },
            { value: "no", label: t("admissions.classes.no") },
          ]}
        />
        {young === "no" && (
          <CheckField label={t("admissions.classes.stepsOn")} hint={t("admissions.classes.stepsNote")} isSelected={steps} onChange={setSteps} />
        )}
        {age("min", now?.min_age_months)}
        {age("max", now?.max_age_months)}
        <TextField name="reference_date" type="date" label={t("admissions.classes.referenceDate")} hint={t("admissions.classes.referenceDateHint")} defaultValue={now?.reference_date ?? ""} />
        <TextField name="previous_class" label={t("admissions.classes.previousClass")} defaultValue={now?.previous_class ?? ""} maxLength={100} />
        <FieldGroup legend={t("admissions.classes.documents")} errorName="documents" optional>
          {DOCUMENTS.map((d) => (
            <CheckField
              key={d}
              label={t(`admissions.documents.${d}`)}
              isSelected={documents.includes(d)}
              onChange={(on) => setDocuments(on ? [...documents, d] : documents.filter((x) => x !== d))}
            />
          ))}
        </FieldGroup>
        <MoneyField name="application_fee" label={t("admissions.classes.applicationFee")} defaultValue={inRupees(now?.application_fee)} />
        <CheckField label={t("admissions.classes.applicationFeeRequired")} isSelected={required} onChange={setRequired} />
        <MoneyField name="admission_fee" label={t("admissions.classes.admissionFee")} hint={t("admissions.classes.admissionFeeHint")} defaultValue={inRupees(now?.admission_fee)} />
        <SaveButtons pending={save.pending} onClose={onClose} waiting={!now && free.length === 0} />
      </Form>
    </Dialog>
  );
}
