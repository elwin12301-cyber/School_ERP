import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type SalaryPart, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, CheckField, Dialog, Form, Notice, Section, SelectField, TextField } from "../../components";
import { toPaise, useMoney } from "../fees/data";
import { HR, useHrData } from "./data";

const KINDS = ["fund", "insurance", "professional_tax"] as const;
type Kind = (typeof KINDS)[number];

interface RateBody {
  kind: Kind;
  from_day: string;
  values: {
    employee_rate?: number;
    employer_rate?: number;
    limit?: number;
    rounding: "nearest" | "up";
    slabs?: { from_amount: number; amount: number }[];
  };
}

/** The parts of a salary and the rates the school confirmed. */
export function PayRules({ schoolId }: { schoolId: string }) {
  return (
    <>
      <Parts schoolId={schoolId} />
      <Rates schoolId={schoolId} />
    </>
  );
}

function Parts({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState<SalaryPart | "new" | null>(null);
  const parts = useHrData(["parts", schoolId], () =>
    send(api.GET("/hr/schools/{school_id}/salary-parts", { params: { path: { school_id: schoolId } } })),
  );
  return (
    <Section title={t("staffing.pay.parts")}>
      <ul className="plain">
        {parts.data?.items.map((p) => (
          <li key={p.id}>
            <span>
              {p.name}
              <span className="hint">
                {" "}
                {t(`staffing.pay.kinds.${p.kind}`)}
                {!p.active && `, ${t("staffing.leave.notUsed")}`}
              </span>
            </span>
            <Button aria-label={t("academics.editNamed", { name: p.name })} onPress={() => setEditing(p)}>
              {t("common.edit")}
            </Button>
          </li>
        ))}
      </ul>
      <div>
        <Button onPress={() => setEditing("new")}>{t("staffing.pay.addPart")}</Button>
      </div>
      {editing && <PartForm schoolId={schoolId} part={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}
    </Section>
  );
}

function PartForm({ schoolId, part, onClose }: { schoolId: string; part: SalaryPart | null; onClose: () => void }) {
  const { t } = useTranslation();
  const [wage, setWage] = useState(part?.wage ?? false);
  const [active, setActive] = useState(part?.active ?? true);
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.PUT("/hr/schools/{school_id}/salary-parts", {
          params: { path: { school_id: schoolId } },
          body: {
            ...(part && { id: part.id }),
            version: part?.version ?? 0,
            name: v.name ?? "",
            kind: v.kind as "earning",
            wage,
            active,
          },
        }),
      ),
    { refresh: [HR], success: t("staffing.pay.saved"), onDone: onClose },
  );
  return (
    <Dialog title={part ? part.name : t("staffing.pay.addPart")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <TextField name="name" label={t("staffing.leave.typeName")} defaultValue={part?.name} isRequired maxLength={60} />
        <SelectField
          name="kind"
          label={t("staffing.pay.partKind")}
          defaultValue={part?.kind}
          options={["earning", "deduction"].map((k) => ({ value: k, label: t(`staffing.pay.kinds.${k}`) }))}
        />
        <CheckField label={t("staffing.pay.wage")} isSelected={wage} onChange={setWage} />
        <CheckField label={t("staffing.leave.inUse")} isSelected={active} onChange={setActive} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("common.save")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function Rates({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const [kind, setKind] = useState<Kind>("fund");
  const [round, setRound] = useState(0);
  const [wrong, setWrong] = useState(false);
  const path = { params: { path: { school_id: schoolId } } };
  const rates = useHrData(["rates", schoolId], () => send(api.GET("/hr/schools/{school_id}/rates", path)));
  const save = useAction(
    (body: RateBody) => send(api.POST("/hr/schools/{school_id}/rates", { ...path, body })),
    { refresh: [HR], success: t("staffing.pay.saved"), onDone: () => setRound((n) => n + 1) },
  );
  const submit = (v: Record<string, string>) => {
    const from_day = `${v.from_month}-01`;
    const rounding = (v.rounding ?? "nearest") as "nearest" | "up";
    if (kind === "professional_tax") {
      // One line for each step: "from amount, tax".
      const slabs = (v.slabs ?? "")
        .split(";")
        .map((s) => s.trim())
        .filter(Boolean)
        .map((s) => s.split(":").map((x) => toPaise(x.trim())));
      const typed = slabs.flatMap(([from, tax, ...more]) =>
        typeof from === "number" && typeof tax === "number" && !more.length ? [{ from_amount: from, amount: tax }] : [],
      );
      if (typed.length !== slabs.length) return setWrong(true);
      setWrong(false);
      return void save.run({
        kind,
        from_day,
        values: { rounding, slabs: typed },
      });
    }
    const limit = v.limit ? toPaise(v.limit) : undefined;
    if (limit === null) return setWrong(true);
    setWrong(false);
    void save.run({
      kind,
      from_day,
      values: {
        rounding,
        employee_rate: Math.round(Number(v.employee_rate) * 100),
        employer_rate: Math.round(Number(v.employer_rate) * 100),
        ...(limit !== undefined && { limit }),
      },
    });
  };
  return (
    <Section title={t("staffing.pay.rates")}>
      <Notice>{t("staffing.pay.ratesWarning")}</Notice>
      <ul className="plain">
        {rates.data?.items.map((r) => (
          <li key={r.id}>
            <span>
              {t(`staffing.pay.rateKinds.${r.kind}`)}
              <span className="hint">
                {" "}
                {r.kind === "professional_tax"
                  ? (r.values.slabs ?? []).map((s) => `${money(s.from_amount)}: ${money(s.amount)}`).join("; ")
                  : [
                      `${(r.values.employee_rate ?? 0) / 100}% + ${(r.values.employer_rate ?? 0) / 100}%`,
                      r.values.limit ? t("staffing.pay.upTo", { amount: money(r.values.limit) }) : "",
                    ].join(" ")}
              </span>
            </span>
            <span>{t("staffing.pay.fromDay", { date: dates.date(r.from_day), name: r.confirmed_by })}</span>
          </li>
        ))}
      </ul>
      <Form key={`${kind}-${round}`} label={t("staffing.pay.confirm")} error={save.error} onSubmit={submit}>
        {wrong && <Notice kind="error">{t("staffing.pay.badAmount")}</Notice>}
        <SelectField
          label={t("staffing.pay.rateKind")}
          value={kind}
          onChange={(e) => setKind(e.target.value as Kind)}
          options={KINDS.map((k) => ({ value: k, label: t(`staffing.pay.rateKinds.${k}`) }))}
        />
        <TextField name="from_month" type="month" label={t("staffing.pay.fromMonth")} isRequired />
        {kind === "professional_tax" ? (
          <TextField name="slabs" label={t("staffing.pay.slabs")} hint={t("staffing.pay.slabsHint")} />
        ) : (
          <>
            <TextField name="employee_rate" type="number" inputMode="decimal" label={t("staffing.pay.employeeRate")} isRequired />
            <TextField name="employer_rate" type="number" inputMode="decimal" label={t("staffing.pay.employerRate")} isRequired />
            <TextField name="limit" inputMode="decimal" label={t(`staffing.pay.limit.${kind}`)} />
            <SelectField
              name="rounding"
              label={t("staffing.pay.rounding")}
              options={["nearest", "up"].map((r) => ({ value: r, label: t(`staffing.pay.roundings.${r}`) }))}
            />
          </>
        )}
        <div className="actions">
          <Button type="submit" isPending={save.pending}>
            {t("staffing.pay.confirm")}
          </Button>
        </div>
      </Form>
    </Section>
  );
}
