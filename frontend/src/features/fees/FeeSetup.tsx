import { useState } from "react";
import { useTranslation } from "react-i18next";

import {
  type AcademicYear,
  api,
  type ConcessionKind,
  type FeeHead,
  type FeePlan,
  type FeeSettings,
  send,
} from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  CheckField,
  Details,
  Dialog,
  EmptyState,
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
import { Loaded, usualYear, useYears } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";
import {
  FEES,
  inRupees,
  MoneyField,
  toPaise,
  useConcessionKinds,
  useFeeHeads,
  useFeePlan,
  useFeeSettings,
  useMoney,
} from "./data";

export function FeeSetup() {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const found = useStudentSchools("fee.view");
  const school = found.school;
  const years = useYears(school?.id);
  const [chosen, setChosen] = useState("");
  const heads = useFeeHeads(school?.id);
  if (found.query.isPending) return <Loading />;
  if (!school) return <NotFound />;
  const changes = can("fee.settings", school.id) && school.status === "active";
  return (
    <Page title={t("fees.setup.title")} actions={<LinkButton to="/fees">{t("fees.back")}</LinkButton>}>
      <Notice>{t("fees.setup.advice")}</Notice>
      <SchoolChoice found={found} />
      <Loaded query={heads}>{(rows) => <Heads schoolId={school.id} rows={rows} changes={changes} />}</Loaded>
      <Loaded query={years}>
        {(list) => {
          const year = list.find((y) => y.id === chosen) ?? usualYear(list);
          if (!year) return <EmptyState>{t("students.import.noYear")}</EmptyState>;
          return (
            <>
              <SelectField
                label={t("academics.year")}
                value={year.id}
                onChange={(e) => setChosen(e.target.value)}
                options={list.map((y) => ({ value: y.id, label: y.name }))}
              />
              <Plan key={year.id} year={year} years={list} heads={heads.data ?? []} changes={changes && year.status !== "closed"} />
            </>
          );
        }}
      </Loaded>
      <Kinds schoolId={school.id} changes={changes} />
      <Rules schoolId={school.id} changes={changes} />
    </Page>
  );
}

const APPLIES = ["everyone", "new_students", "optional"] as const;
const done = (success: string, onDone: () => void) => ({ refresh: [FEES], success, onDone });

function Heads({ schoolId, rows, changes }: { schoolId: string; rows: FeeHead[]; changes: boolean }) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState<FeeHead | "new" | null>(null);
  const now = editing === "new" ? null : editing;
  const save = useAction(async (v: Record<string, string>, status?: "active" | "inactive") => {
    if (now) {
      const params = { path: { fee_head_id: now.id } };
      await send(api.PATCH("/fee-heads/{fee_head_id}", { params, body: { version: now.version, ...(status ? { status } : { name: v.name }) } }));
    } else {
      const params = { path: { school_id: schoolId } };
      await send(
        api.POST("/schools/{school_id}/fee-heads", { params, body: { name: v.name ?? "", applies_to: v.applies_to as "everyone" } }),
      );
    }
  }, done(t("fees.saved"), () => setEditing(null)));
  return (
    <Section title={t("fees.setup.heads")}>
      {!rows.length && <EmptyState>{t("fees.setup.noHeads")}</EmptyState>}
      <ul className="plain">
        {rows.map((h) => (
          <li key={h.id}>
            <span>
              {h.name} {h.status === "inactive" && <Status value="inactive" />}
              <span className="hint">{t(`fees.setup.applies.${h.applies_to}`)}</span>
            </span>
            {changes && (
              <Button aria-label={t("academics.editNamed", { name: h.name })} onPress={() => setEditing(h)}>
                {t("common.edit")}
              </Button>
            )}
          </li>
        ))}
      </ul>
      {changes && (
        <div>
          <Button onPress={() => setEditing("new")}>{t("fees.setup.addHead")}</Button>
        </div>
      )}
      {editing && (
        <NamedDialog title={t(now ? "fees.setup.editHead" : "fees.setup.addHead")} now={now} save={save} onClose={() => setEditing(null)}>
          {!now && (
            <SelectField
              name="applies_to"
              label={t("fees.setup.for")}
              hint={t("fees.setup.forHint")}
              options={APPLIES.map((a) => ({ value: a, label: t(`fees.setup.applies.${a}`) }))}
            />
          )}
        </NamedDialog>
      )}
    </Section>
  );
}

type NamedProps = {
  title: string;
  now: { name: string; status: "active" | "inactive" } | null;
  save: ReturnType<typeof useAction<[Record<string, string>, ("active" | "inactive")?], void>>;
  children?: React.ReactNode;
  onClose: () => void;
};

function NamedDialog({ title, now, save, children, onClose }: NamedProps) {
  const { t } = useTranslation();
  const other = now?.status === "active" ? "inactive" : "active";
  return (
    <Dialog title={title} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <TextField name="name" label={t("students.name")} defaultValue={now?.name} isRequired maxLength={200} autoFocus />
        {children}
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("fees.setup.save")}
          </Button>
          {now && (
            <Button isPending={save.pending} onPress={() => void save.run({}, other)}>
              {t(other === "inactive" ? "academics.deactivate" : "academics.activate")}
            </Button>
          )}
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

type PlanProps = { year: AcademicYear; years: AcademicYear[]; heads: FeeHead[]; changes: boolean };

function Plan({ year, years, heads, changes }: PlanProps) {
  const query = useFeePlan(year.id);
  return <Loaded query={query}>{(plan) => <PlanDetails plan={plan} year={year} years={years} heads={heads} changes={changes} />}</Loaded>;
}

function PlanDetails({ plan, year, years, heads, changes }: PlanProps & { plan: FeePlan }) {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const [asking, setAsking] = useState<"parts" | "copy" | { classId: string } | null>(null);
  const close = () => setAsking(null);
  const chosen = typeof asking === "object" && asking ? plan.classes.find((c) => c.class_id === asking.classId) : undefined;
  return (
    <>
      <Section title={t("fees.setup.parts")}>
        {!plan.instalments.length && <EmptyState>{t("fees.setup.noParts")}</EmptyState>}
        <ul className="plain">
          {plan.instalments.map((i) => (
            <li key={i.id}>
              <span>{i.name}</span>
              <span>{t("fees.dueOn", { date: dates.date(i.due_on) })}</span>
            </li>
          ))}
        </ul>
        {changes && (
          <div className="actions">
            <Button onPress={() => setAsking("parts")}>{t("fees.setup.editParts")}</Button>
            {plan.instalments.length > 0 && years.some((y) => y.starts_on > year.starts_on) && (
              <Button onPress={() => setAsking("copy")}>{t("fees.setup.copy")}</Button>
            )}
          </div>
        )}
      </Section>
      {plan.instalments.length > 0 && (
        <Section title={t("fees.setup.amounts")}>
          <ul className="plain">
            {plan.classes.map((c) => (
              <li key={c.class_id}>
                <span>
                  {c.class_name}
                  {c.charged_students > 0 && <span className="hint">{t("fees.setup.charged", { count: c.charged_students })}</span>}
                </span>
                <span className="actions">
                  <strong>{c.amounts.length ? money(c.total) : t("fees.setup.notSet")}</strong>
                  {changes && heads.length > 0 && (
                    <Button aria-label={t("academics.editNamed", { name: c.class_name })} onPress={() => setAsking({ classId: c.class_id })}>
                      {t("common.edit")}
                    </Button>
                  )}
                </span>
              </li>
            ))}
          </ul>
        </Section>
      )}
      {asking === "parts" && <Parts plan={plan} year={year} onClose={close} />}
      {asking === "copy" && <Copy plan={plan} years={years.filter((y) => y.starts_on > year.starts_on && y.status !== "closed")} onClose={close} />}
      {chosen && <Amounts plan={plan} item={chosen} heads={heads.filter((h) => h.status === "active")} onClose={close} />}
    </>
  );
}

function Parts({ plan, year, onClose }: { plan: FeePlan; year: AcademicYear; onClose: () => void }) {
  const { t } = useTranslation();
  const [rows, setRows] = useState(
    plan.instalments.length
      ? plan.instalments.map((i) => ({ key: i.id, id: i.id as string | null, name: i.name, due_on: i.due_on }))
      : [{ key: "0", id: null, name: "", due_on: year.starts_on }],
  );
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.PUT("/academic-years/{year_id}/fee-plan/instalments", {
          params: { path: { year_id: plan.year_id } },
          body: {
            version: plan.version,
            instalments: rows.map((r, i) => ({ id: r.id, name: v[`instalments.${i}.name`] ?? "", due_on: v[`instalments.${i}.due_on`] ?? "" })),
          },
        }),
      ),
    done(t("fees.saved"), onClose),
  );
  return (
    <Dialog title={t("fees.setup.editParts")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        {rows.map((r, i) => (
          <fieldset key={r.key} className="row" aria-label={t("fees.setup.partNumber", { number: i + 1 })}>
            <TextField name={`instalments.${i}.name`} label={t("students.name")} defaultValue={r.name} isRequired maxLength={200} />
            <TextField name={`instalments.${i}.due_on`} type="date" label={t("fees.dueDate")} defaultValue={r.due_on} isRequired />
            {rows.length > 1 && (
              <Button kind="quiet" aria-label={t("fees.setup.removePart", { number: i + 1 })} onPress={() => setRows(rows.filter((x) => x.key !== r.key))}>
                {t("common.remove")}
              </Button>
            )}
          </fieldset>
        ))}
        <div>
          <Button onPress={() => setRows([...rows, { key: String(Date.now()), id: null, name: "", due_on: "" }])}>{t("fees.setup.addPart")}</Button>
        </div>
        <SaveButtons pending={save.pending} onClose={onClose} />
      </Form>
    </Dialog>
  );
}

function SaveButtons({ pending, onClose, action }: { pending: boolean; onClose: () => void; action?: string }) {
  const { t } = useTranslation();
  return (
    <div className="actions">
      <Button type="submit" kind="primary" isPending={pending}>
        {action ?? t("fees.setup.save")}
      </Button>
      <Button onPress={onClose}>{t("common.cancel")}</Button>
    </div>
  );
}

function Amounts({ plan, item, heads, onClose }: { plan: FeePlan; item: FeePlan["classes"][number]; heads: FeeHead[]; onClose: () => void }) {
  const { t } = useTranslation();
  const money = useMoney();
  const key = (head: string, part: string) => `${head} ${part}`;
  const [values, setValues] = useState<Record<string, string>>(
    Object.fromEntries(item.amounts.map((a) => [key(a.fee_head_id, a.instalment_id), inRupees(a.amount)])),
  );
  const total = Object.values(values).reduce((sum, v) => sum + (toPaise(v) ?? 0), 0);
  const save = useAction(
    () =>
      send(
        api.PUT("/academic-years/{year_id}/fee-plan/classes/{class_id}", {
          params: { path: { year_id: plan.year_id, class_id: item.class_id } },
          body: {
            version: plan.version,
            amounts: heads.flatMap((h) =>
              plan.instalments.flatMap((i) => {
                const amount = toPaise(values[key(h.id, i.id)]);
                return amount ? [{ fee_head_id: h.id, instalment_id: i.id, amount }] : [];
              }),
            ),
          },
        }),
      ),
    done(t("fees.saved"), onClose),
  );
  return (
    <Dialog title={t("fees.setup.amountsOf", { name: item.class_name })} onClose={onClose}>
      <Form error={save.error} onSubmit={() => void save.run()}>
        {item.charged_students > 0 && <Notice>{t("fees.setup.noChange")}</Notice>}
        {heads.map((h) => (
          <fieldset key={h.id}>
            <legend>{h.name}</legend>
            <div className="row">
              {plan.instalments.map((i) => (
                <MoneyField
                  key={i.id}
                  label={i.name}
                  value={values[key(h.id, i.id)] ?? ""}
                  onChange={(v) => setValues({ ...values, [key(h.id, i.id)]: v })}
                />
              ))}
            </div>
          </fieldset>
        ))}
        <p role="status">{t("fees.setup.total", { amount: money(total) })}</p>
        <SaveButtons pending={save.pending} onClose={onClose} />
      </Form>
    </Dialog>
  );
}

function Copy({ plan, years, onClose }: { plan: FeePlan; years: AcademicYear[]; onClose: () => void }) {
  const { t } = useTranslation();
  const money = useMoney();
  const dates = useDates();
  const [preview, setPreview] = useState<FeePlan | null>(null);
  const [typed, setTyped] = useState<Record<string, string>>({});
  const save = useAction(
    (v: Record<string, string>, asPreview: boolean) =>
      send(
        api.POST("/academic-years/{year_id}/fee-plan/copy", {
          params: { path: { year_id: plan.year_id } },
          body: {
            to_year_id: v.to_year_id ?? "",
            increase_percent: Number(v.percent || 0),
            round_to: Number(v.round_to),
            preview: asPreview,
          },
        }),
      ).then((result) => ({ result, asPreview })),
    {
      refresh: [FEES],
      onDone: ({ result, asPreview }) => (asPreview ? setPreview(result) : onClose()),
    },
  );
  return (
    <Dialog title={t("fees.setup.copy")} onClose={onClose}>
      <Form
        error={save.error}
        onSubmit={(v) => {
          if (preview) return void save.run(typed, false);
          setTyped(v);
          void save.run(v, true);
        }}
      >
        {preview ? (
          <>
            <p>{t("fees.setup.copyCheck")}</p>
            <Details items={preview.classes.filter((c) => c.amounts.length).map((c) => [c.class_name, money(c.total)])} />
            <Details items={preview.instalments.map((i) => [i.name, dates.date(i.due_on)])} />
          </>
        ) : (
          <>
            <SelectField name="to_year_id" label={t("fees.setup.toYear")} options={years.map((y) => ({ value: y.id, label: y.name }))} />
            <TextField name="percent" label={t("fees.setup.increase")} hint={t("fees.setup.increaseHint")} inputMode="decimal" pattern="-?[0-9]{1,3}(\.[0-9]{1,2})?" defaultValue="0" isRequired />
            <SelectField
              name="round_to"
              label={t("fees.setup.round")}
              options={[100, 1000, 5000, 10000].map((n) => ({ value: String(n), label: money(n) }))}
              defaultValue="1000"
            />
          </>
        )}
        <SaveButtons pending={save.pending} onClose={onClose} action={t(preview ? "fees.setup.copy" : "fees.setup.check")} />
      </Form>
    </Dialog>
  );
}

function Kinds({ schoolId, changes }: { schoolId: string; changes: boolean }) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState<ConcessionKind | "new" | null>(null);
  const query = useConcessionKinds(schoolId);
  const now = editing === "new" ? null : editing;
  const save = useAction(async (v: Record<string, string>, status?: "active" | "inactive") => {
    if (now) {
      const params = { path: { concession_kind_id: now.id } };
      const change = status ? { status } : { name: v.name };
      await send(api.PATCH("/concession-kinds/{concession_kind_id}", { params, body: { version: now.version, ...change } }));
    } else {
      const params = { path: { school_id: schoolId } };
      await send(api.POST("/schools/{school_id}/concession-kinds", { params, body: { name: v.name ?? "" } }));
    }
  }, done(t("fees.saved"), () => setEditing(null)));
  return (
    <Section title={t("fees.setup.kinds")}>
      <Loaded query={query}>
        {(rows) =>
          rows.length ? (
            <ul className="plain">
              {rows.map((k) => (
                <li key={k.id}>
                  <span>
                    {k.name} {k.status === "inactive" && <Status value="inactive" />}
                  </span>
                  {changes && (
                    <Button aria-label={t("academics.editNamed", { name: k.name })} onPress={() => setEditing(k)}>
                      {t("common.edit")}
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState>{t("fees.setup.noKinds")}</EmptyState>
          )
        }
      </Loaded>
      {changes && (
        <div>
          <Button onPress={() => setEditing("new")}>{t("fees.setup.addKind")}</Button>
        </div>
      )}
      {editing && (
        <NamedDialog title={t(now ? "fees.setup.editKind" : "fees.setup.addKind")} now={now} save={save} onClose={() => setEditing(null)} />
      )}
    </Section>
  );
}

function Rules({ schoolId, changes }: { schoolId: string; changes: boolean }) {
  const query = useFeeSettings(schoolId);
  if (!changes) return null;
  return <Loaded query={query}>{(now) => <RulesForm key={now.version} now={now} />}</Loaded>;
}

function RulesForm({ now }: { now: FeeSettings }) {
  const { t } = useTranslation();
  const [late, setLate] = useState(!!now.late_rule);
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.PATCH("/schools/{school_id}/fee-settings", {
          params: { path: { school_id: now.school_id } },
          body: {
            version: now.version,
            receipt_prefix: v.receipt_prefix ?? "",
            cheque_return_charge: toPaise(v.fine),
            late_rule: late
              ? {
                  days_of_grace: Number(v.grace),
                  per: v.per as "once",
                  amount: toPaise(v.late_amount) ?? 0,
                  maximum: toPaise(v.maximum),
                }
              : null,
          },
        }),
      ),
    { refresh: [FEES], success: t("fees.saved") },
  );
  return (
    <Section title={t("fees.setup.rules")}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <TextField
          name="receipt_prefix"
          label={t("fees.setup.prefix")}
          hint={t("fees.setup.prefixHint", { number: now.next_receipt })}
          defaultValue={now.receipt_prefix}
          maxLength={20}
        />
        <MoneyField name="fine" label={t("fees.setup.fine")} defaultValue={inRupees(now.cheque_return_charge)} />
        <CheckField label={t("fees.setup.late")} hint={t("fees.setup.lateHint")} isSelected={late} onChange={setLate} />
        {late && (
          <>
            <TextField
              name="grace"
              label={t("fees.setup.grace")}
              inputMode="numeric"
              pattern="[0-9]{1,2}"
              defaultValue={String(now.late_rule?.days_of_grace ?? 10)}
              isRequired
            />
            <SelectField
              name="per"
              label={t("fees.setup.per")}
              defaultValue={now.late_rule?.per ?? "once"}
              options={(["once", "day"] as const).map((p) => ({ value: p, label: t(`fees.setup.pers.${p}`) }))}
            />
            <MoneyField name="late_amount" label={t("fees.amount")} defaultValue={inRupees(now.late_rule?.amount)} isRequired />
            <MoneyField name="maximum" label={t("fees.setup.maximum")} defaultValue={inRupees(now.late_rule?.maximum)} />
          </>
        )}
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("fees.setup.saveRules")}
          </Button>
        </div>
      </Form>
    </Section>
  );
}
