import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { type PayMonth, type SalarySlip, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { usePermissions } from "../../app/permissions";
import { Button, Dialog, Form, Loading, Notice, Page, Section, SelectField, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { toPaise, useMoney } from "../fees/data";
import { SchoolChoice, saveFile, useStudentSchools } from "../students/data";
import { HR, useHrData, useMonthName } from "./data";
import { PayRules } from "./PayRules";
import { SlipView } from "./SlipView";

/** The months of salaries of a school (Story 4). */
export function PayrollPage() {
  const { t } = useTranslation();
  const prepares = useStudentSchools("payroll.prepare");
  const approves = useStudentSchools("payroll.approve");
  if (prepares.query.isPending) return <Loading />;
  const found = prepares.school ? prepares : approves;
  if (!found.school) return <NotFound />;
  return (
    <Page title={t("staffing.pay.title")}>
      <SchoolChoice found={found} />
      <School key={found.school.id} schoolId={found.school.id} />
    </Page>
  );
}

function School({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const monthName = useMonthName();
  const prepares = can("payroll.prepare", schoolId);
  const path = { params: { path: { school_id: schoolId } } };
  const months = useHrData(["months", schoolId], () => send(api.GET("/hr/schools/{school_id}/payroll", path)));
  const [chosen, setChosen] = useState("");
  return (
    <>
      {prepares && <Prepare schoolId={schoolId} onMade={setChosen} />}
      <Loaded query={months}>
        {(now) => {
          const month = now.items.find((m) => m.id === chosen) ?? now.items[0];
          if (!month) return <Notice>{t("staffing.pay.none")}</Notice>;
          return (
            <>
              <SelectField
                label={t("staffing.pay.shownMonth")}
                value={month.id}
                onChange={(e) => setChosen(e.target.value)}
                options={now.items.map((m) => ({
                  value: m.id,
                  label: `${monthName(m.month)}, ${t(`staffing.pay.states.${m.status}`)}`,
                }))}
              />
              <Month key={month.id} id={month.id} schoolId={schoolId} />
            </>
          );
        }}
      </Loaded>
      {prepares && <People schoolId={schoolId} />}
      {prepares && <PayRules schoolId={schoolId} />}
    </>
  );
}

function Prepare({ schoolId, onMade }: { schoolId: string; onMade: (id: string) => void }) {
  const { t } = useTranslation();
  // The month just ended is the one that is normally paid.
  const [month, setMonth] = useState(() => {
    const day = new Date();
    day.setDate(0);
    return day.toLocaleDateString("en-CA").slice(0, 7);
  });
  const prepare = useAction(
    () =>
      send(api.POST("/hr/schools/{school_id}/payroll", { params: { path: { school_id: schoolId } }, body: { month } })),
    { refresh: [HR], success: t("staffing.pay.prepared"), onDone: (made) => onMade(made.month.id) },
  );
  return (
    <Form error={prepare.error} onSubmit={() => void prepare.run()}>
      <TextField type="month" label={t("staffing.attendance.month")} value={month} onChange={setMonth} isRequired />
      <div className="actions">
        <Button type="submit" kind="primary" isPending={prepare.pending}>
          {t("staffing.pay.prepare")}
        </Button>
      </div>
    </Form>
  );
}

function Month({ id, schoolId }: { id: string; schoolId: string }) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const money = useMoney();
  const path = { params: { path: { month_id: id } } };
  const detail = useHrData(["payMonth", id], () => send(api.GET("/hr/payroll/{month_id}", path)));
  const [open, setOpen] = useState<SalarySlip | null>(null);
  return (
    <Loaded query={detail}>
      {({ month, slips, skipped }) => (
        <>
          <p>{t("staffing.pay.totals", { gross: money(month.gross), net: money(month.net), by: month.prepared_by })}</p>
          {month.approved_by && <p>{t("staffing.pay.approvedBy", { name: month.approved_by })}</p>}
          {skipped.length > 0 && <Notice>{t("staffing.pay.skipped", { names: skipped.join(", ") })}</Notice>}
          <ul className="plain">
            {slips.map((slip) => (
              <li key={slip.id}>
                <Button kind="quiet" onPress={() => setOpen(slip)}>
                  {slip.full_name}
                </Button>
                <span>{money(slip.net)}</span>
              </li>
            ))}
          </ul>
          {month.status === "draft" && can("payroll.approve", schoolId) && <Approve month={month} />}
          {can("payroll.prepare", schoolId) && month.status === "approved" && <MarkPaid month={month} />}
          {can("payroll.prepare", schoolId) && month.status !== "draft" && <BankFile month={month} />}
          {open && (
            <Dialog title={open.full_name} onClose={() => setOpen(null)}>
              <SlipView slip={open} />
              {month.status === "draft" && can("payroll.prepare", schoolId) && (
                <Typed monthId={id} slip={open} onSaved={setOpen} />
              )}
              <div className="actions">
                <Button onPress={() => setOpen(null)}>{t("common.close")}</Button>
              </div>
            </Dialog>
          )}
        </>
      )}
    </Loaded>
  );
}

/** Income tax, a correction and the advance, typed for one person in a draft. */
function Typed({ monthId, slip, onSaved }: { monthId: string; slip: SalarySlip; onSaved: (slip: SalarySlip) => void }) {
  const { t } = useTranslation();
  const [wrong, setWrong] = useState(false);
  const save = useAction(
    (body: { income_tax?: number; adjustment?: number; adjustment_reason?: string; advance_amount?: number }) =>
      send(
        api.PUT("/hr/payroll/{month_id}/staff/{staff_id}", {
          params: { path: { month_id: monthId, staff_id: slip.staff_id } },
          body,
        }),
      ),
    { refresh: [HR], success: t("staffing.pay.saved"), onDone: onSaved },
  );
  const submit = (v: Record<string, string>) => {
    const tax = v.income_tax ? toPaise(v.income_tax) : undefined;
    const advance = v.advance_amount ? toPaise(v.advance_amount) : undefined;
    const text = v.adjustment?.trim() ?? "";
    const size = text ? toPaise(text.replace(/^-/, "")) : undefined;
    if (tax === null || advance === null || size === null) return setWrong(true);
    setWrong(false);
    void save.run({
      ...(tax !== undefined && { income_tax: tax }),
      ...(advance !== undefined && { advance_amount: advance }),
      ...(size !== undefined && { adjustment: text.startsWith("-") ? -size : size }),
      ...(v.adjustment_reason && { adjustment_reason: v.adjustment_reason }),
    });
  };
  return (
    <Form error={save.error} onSubmit={submit}>
      {wrong && <Notice kind="error">{t("staffing.pay.badAmount")}</Notice>}
      <TextField name="income_tax" label={t("staffing.pay.lines.income_tax")} inputMode="decimal" />
      <TextField name="adjustment" label={t("staffing.pay.lines.adjustment")} hint={t("staffing.pay.adjustmentHint")} />
      <TextField name="adjustment_reason" label={t("common.reason")} maxLength={500} />
      <TextField name="advance_amount" label={t("staffing.pay.advanceNow")} inputMode="decimal" />
      <div className="actions">
        <Button type="submit" isPending={save.pending}>
          {t("common.save")}
        </Button>
      </div>
    </Form>
  );
}

function Approve({ month }: { month: PayMonth }) {
  const { t } = useTranslation();
  const approve = useAction(
    () =>
      send(
        api.POST("/hr/payroll/{month_id}/approve", {
          params: { path: { month_id: month.id } },
          body: { version: month.version },
        }),
      ),
    { refresh: [HR], success: t("staffing.pay.approved") },
  );
  return (
    <Form error={approve.error} onSubmit={() => void approve.run()}>
      <p>{t("staffing.pay.approveHint")}</p>
      <div className="actions">
        <Button type="submit" kind="primary" isPending={approve.pending}>
          {t("staffing.pay.approve")}
        </Button>
      </div>
    </Form>
  );
}

function MarkPaid({ month }: { month: PayMonth }) {
  const { t } = useTranslation();
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/hr/payroll/{month_id}/paid", {
          params: { path: { month_id: month.id } },
          body: {
            version: month.version,
            paid_on: v.paid_on ?? "",
            method: v.method as "cash",
            ...(v.reference && { reference: v.reference }),
          },
        }),
      ),
    { refresh: [HR], success: t("staffing.pay.markedPaid") },
  );
  return (
    <Section title={t("staffing.pay.markPaid")}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <TextField name="paid_on" type="date" label={t("staffing.pay.paidOn")} isRequired />
        <SelectField
          name="method"
          label={t("staffing.pay.method")}
          options={["bank_transfer", "cheque", "cash"].map((m) => ({ value: m, label: t(`staffing.pay.methods.${m}`) }))}
        />
        <TextField name="reference" label={t("staffing.pay.reference")} maxLength={100} />
        <div className="actions">
          <Button type="submit" isPending={save.pending}>
            {t("staffing.pay.markPaid")}
          </Button>
        </div>
      </Form>
    </Section>
  );
}

function BankFile({ month }: { month: PayMonth }) {
  const { t } = useTranslation();
  const download = useAction(async () => {
    const data = await send(
      api.GET("/hr/payroll/{month_id}/bank-file", { params: { path: { month_id: month.id } }, parseAs: "blob" }),
    );
    saveFile(data as unknown as Blob, `salaries-${month.month}.xlsx`);
  });
  return (
    <Form error={download.error} onSubmit={() => void download.run()}>
      <div className="actions">
        <Button type="submit" isPending={download.pending}>
          {t("staffing.pay.bankFile")}
        </Button>
      </div>
    </Form>
  );
}

function People({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const list = useHrData(["payStaff", schoolId], () =>
    send(api.GET("/hr/schools/{school_id}/payroll-staff", { params: { path: { school_id: schoolId } } })),
  );
  return (
    <Section title={t("staffing.pay.people")}>
      <ul className="plain">
        {list.data?.items.map((p) => (
          <li key={p.staff_id}>
            <Link to={`/payroll/staff/${p.staff_id}?name=${encodeURIComponent(p.full_name)}&school=${schoolId}`}>
              {p.full_name}
            </Link>
            <span className="hint">
              {p.employee_number}, {p.designation}
              {!p.has_salary && `, ${t("staffing.pay.noSalary")}`}
            </span>
          </li>
        ))}
      </ul>
    </Section>
  );
}
