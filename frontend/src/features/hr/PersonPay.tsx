import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams, useSearchParams } from "react-router";

import { type StaffNumbers, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, Details, Form, LinkButton, Notice, Page, Section, TextField } from "../../components";
import { toPaise, useMoney } from "../fees/data";
import { HR, useHrData } from "./data";

const NUMBERS = ["pan", "bank_account", "bank_code", "fund_number", "insurance_number"] as const;

/** Salary, numbers for payment and advances of one person. */
export function PersonPay() {
  const { t } = useTranslation();
  const { id = "" } = useParams();
  const [params] = useSearchParams();
  const school = params.get("school") ?? "";
  return (
    <Page
      title={params.get("name") ?? t("staffing.pay.title")}
      actions={<LinkButton to={`/payroll?school=${school}`}>{t("staffing.pay.back")}</LinkButton>}
    >
      <Salary staffId={id} schoolId={school} />
      <Numbers staffId={id} />
      <Advances staffId={id} />
    </Page>
  );
}

function Salary({ staffId, schoolId }: { staffId: string; schoolId: string }) {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const [round, setRound] = useState(0);
  const [wrong, setWrong] = useState(false);
  const path = { params: { path: { staff_id: staffId } } };
  const parts = useHrData(["parts", schoolId], () =>
    send(api.GET("/hr/schools/{school_id}/salary-parts", { params: { path: { school_id: schoolId } } })),
  );
  const history = useHrData(["salaries", staffId], () => send(api.GET("/hr/staff/{staff_id}/salaries", path)));
  const save = useAction(
    (from_day: string, lines: { part_id: string; amount: number }[]) =>
      send(api.POST("/hr/staff/{staff_id}/salaries", { ...path, body: { from_day, lines } })),
    { refresh: [HR], success: t("staffing.pay.saved"), onDone: () => setRound((n) => n + 1) },
  );
  const active = parts.data?.items.filter((p) => p.active) ?? [];
  const current = history.data?.items[0];
  const name = (id: string) => parts.data?.items.find((p) => p.id === id)?.name ?? "";
  const submit = (v: Record<string, string>) => {
    const typed = active.filter((p) => v[p.id]).map((p) => ({ part_id: p.id, amount: toPaise(v[p.id]) }));
    if (!typed.length || typed.some((x) => x.amount === null)) return setWrong(true);
    setWrong(false);
    void save.run(v.from_day ?? "", typed as { part_id: string; amount: number }[]);
  };
  return (
    <Section title={t("staffing.pay.salary")}>
      {history.data?.items.map((s) => (
        <div key={s.at}>
          <h3>{t("staffing.pay.fromDay", { date: dates.date(s.from_day), name: s.by })}</h3>
          <Details items={s.lines.map((l) => [name(l.part_id), money(l.amount)])} />
        </div>
      ))}
      {active.length === 0 ? (
        <Notice>{t("staffing.pay.noParts")}</Notice>
      ) : (
        <Form key={round} label={t("staffing.pay.newSalary")} error={save.error} onSubmit={submit}>
          {wrong && <Notice kind="error">{t("staffing.pay.badAmount")}</Notice>}
          <TextField name="from_day" type="date" label={t("staffing.pay.salaryFrom")} isRequired />
          {active.map((p) => {
            const old = current?.lines.find((l) => l.part_id === p.id);
            return (
              <TextField
                key={p.id}
                name={p.id}
                label={p.name}
                inputMode="decimal"
                defaultValue={old ? String(old.amount / 100) : ""}
              />
            );
          })}
          <div className="actions">
            <Button type="submit" kind="primary" isPending={save.pending}>
              {t("staffing.pay.newSalary")}
            </Button>
          </div>
        </Form>
      )}
    </Section>
  );
}

function Numbers({ staffId }: { staffId: string }) {
  const { t } = useTranslation();
  const path = { params: { path: { staff_id: staffId } } };
  const [shown, setShown] = useState<StaffNumbers | null>(null);
  // Loaded only when asked for: it needs a fresh confirmation and each viewing is recorded.
  const show = useAction(() => send(api.GET("/hr/staff/{staff_id}/identity", path)), { onDone: setShown });
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.PUT("/hr/staff/{staff_id}/identity", {
          ...path,
          body: { version: shown?.version ?? 0, ...Object.fromEntries(NUMBERS.map((n) => [n, v[n] || null])) },
        }),
      ),
    { success: t("staffing.pay.saved"), onDone: setShown },
  );
  return (
    <Section title={t("staffing.pay.numbers")}>
      {!shown ? (
        <>
          {show.error && <Notice kind="error">{show.error.message}</Notice>}
          <div>
            <Button isPending={show.pending} onPress={() => void show.run()}>
              {t("staffing.pay.showNumbers")}
            </Button>
          </div>
        </>
      ) : (
        <Form key={shown.version} error={save.error} onSubmit={(v) => void save.run(v)}>
          {NUMBERS.map((n) => (
            <TextField key={n} name={n} label={t(`staffing.pay.number.${n}`)} defaultValue={shown[n] ?? ""} maxLength={30} />
          ))}
          <div className="actions">
            <Button type="submit" isPending={save.pending}>
              {t("common.save")}
            </Button>
          </div>
        </Form>
      )}
    </Section>
  );
}

function Advances({ staffId }: { staffId: string }) {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const [round, setRound] = useState(0);
  const [wrong, setWrong] = useState(false);
  const path = { params: { path: { staff_id: staffId } } };
  const list = useHrData(["advances", staffId], () => send(api.GET("/hr/staff/{staff_id}/advances", path)));
  const save = useAction(
    (body: { amount: number; monthly: number; given_on: string; reason: string }) =>
      send(api.POST("/hr/staff/{staff_id}/advances", { ...path, body })),
    { refresh: [HR], success: t("staffing.pay.saved"), onDone: () => setRound((n) => n + 1) },
  );
  const close = useAction(
    (id: string, version: number) =>
      send(
        api.PATCH("/hr/advances/{advance_id}", {
          params: { path: { advance_id: id } },
          body: { version, closed: true, reason: t("staffing.pay.closedReason") },
        }),
      ),
    { refresh: [HR], success: t("staffing.pay.saved") },
  );
  const submit = (v: Record<string, string>) => {
    const amount = toPaise(v.amount);
    const monthly = toPaise(v.monthly);
    if (amount === null || monthly === null) return setWrong(true);
    setWrong(false);
    void save.run({ amount, monthly, given_on: v.given_on ?? "", reason: v.reason ?? "" });
  };
  return (
    <Section title={t("staffing.pay.advances")}>
      {close.error && <Notice kind="error">{close.error.message}</Notice>}
      <ul className="plain">
        {list.data?.items.map((a) => (
          <li key={a.id}>
            <span>
              {money(a.amount)}, {dates.date(a.given_on)}
              <span className="hint">
                {" "}
                {t("staffing.pay.recovered", { amount: money(a.recovered), monthly: money(a.monthly) })}
              </span>
            </span>
            {!a.closed && a.recovered < a.amount && (
              <Button
                aria-label={t("staffing.pay.stopOf", { date: dates.date(a.given_on) })}
                onPress={() => void close.run(a.id, a.version)}
              >
                {t("staffing.pay.stop")}
              </Button>
            )}
          </li>
        ))}
      </ul>
      <Form key={round} label={t("staffing.pay.addAdvance")} error={save.error} onSubmit={submit}>
        {wrong && <Notice kind="error">{t("staffing.pay.badAmount")}</Notice>}
        <TextField name="amount" inputMode="decimal" label={t("staffing.pay.amount")} isRequired />
        <TextField name="monthly" inputMode="decimal" label={t("staffing.pay.monthly")} isRequired />
        <TextField name="given_on" type="date" label={t("staffing.pay.givenOn")} isRequired />
        <TextField name="reason" label={t("common.reason")} isRequired minLength={3} maxLength={500} />
        <div className="actions">
          <Button type="submit" isPending={save.pending}>
            {t("staffing.pay.addAdvance")}
          </Button>
        </div>
      </Form>
    </Section>
  );
}
