import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, type OnlinePayment, type PaymentProblem, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, Dialog, Form, LinkButton, Loading, Page, Section, SelectField, Status, Table, TextField, usePages } from "../../components";
import { NotFound } from "../errors/NotFound";
import { FEES, useMoney } from "../fees/data";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { PAYMENTS } from "./data";

const STATES = ["started", "confirmed", "failed", "expired"] as const;
type State = (typeof STATES)[number];

/** What families paid online, and the differences that somebody must look at (Story 5). */
export function OnlinePaymentsPage() {
  const { t } = useTranslation();
  const found = useStudentSchools("payment.view");
  const school = found.school;
  if (found.query.isPending) return <Loading />;
  if (!school) return <NotFound />;
  return (
    <Page
      title={t("onlinePay.title")}
      actions={
        <>
          <LinkButton to="/fees">{t("fees.back")}</LinkButton>
          <LinkButton to={`/fees/online/settlements?school=${school.id}`}>{t("onlinePay.settlements.title")}</LinkButton>
          <LinkButton to={`/fees/online/setup?school=${school.id}`}>{t("onlinePay.setup.title")}</LinkButton>
        </>
      }
    >
      <SchoolChoice found={found} />
      <Problems key={`problems-${school.id}`} schoolId={school.id} />
      <Payments key={school.id} schoolId={school.id} />
    </Page>
  );
}

function Payments({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const [status, setStatus] = useState<State | "">("");
  const [first, setFirst] = useState("");
  const [last, setLast] = useState("");
  const pages = usePages([PAYMENTS, "list", schoolId, status, first, last], (cursor) =>
    send(
      api.GET("/schools/{school_id}/online-payments", {
        params: {
          path: { school_id: schoolId },
          query: {
            ...(status ? { status } : {}),
            ...(first ? { first_day: first } : {}),
            ...(last ? { last_day: last } : {}),
            ...(cursor ? { cursor } : {}),
          },
        },
      }),
    ),
  );
  const check = useAction(
    (attempt_id: string) => send(api.POST("/payment-attempts/{attempt_id}/check", { params: { path: { attempt_id } } })),
    { refresh: [PAYMENTS, FEES], success: t("onlinePay.checked") },
  );
  const details = (p: OnlinePayment) =>
    [
      p.way && t(`onlinePay.ways.${p.way}`),
      p.provider_number,
      p.refunded > 0 && t("onlinePay.refunded", { amount: money(p.refunded) }),
      p.settled_on ? t("onlinePay.settledOn", { date: dates.date(p.settled_on) }) : p.status === "confirmed" && t("onlinePay.notSettled"),
    ]
      .filter(Boolean)
      .join(", ");
  return (
    <Section title={t("onlinePay.payments")}>
      <div className="filters">
        <SelectField
          label={t("onlinePay.state")}
          value={status}
          onChange={(e) => setStatus(e.target.value as State | "")}
          options={[{ value: "", label: t("common.any") }, ...STATES.map((s) => ({ value: s, label: t(`onlinePay.states.${s}`) }))]}
        />
        <TextField type="date" label={t("audit.from")} value={first} onChange={setFirst} />
        <TextField type="date" label={t("audit.to")} value={last} onChange={setLast} />
      </div>
      {check.error && (
        <p className="field-error" role="alert">
          {check.error.message}
        </p>
      )}
      <Table
        label={t("onlinePay.payments")}
        pages={pages}
        rowKey={(p) => p.id}
        empty={t("onlinePay.none")}
        columns={[
          {
            title: t("fees.student"),
            cell: (p) => (
              <>
                {p.student_id ? <Link to={`/fees/students/${p.student_id}`}>{p.full_name}</Link> : p.full_name}
                {p.class_name && <span className="hint">{p.class_name}</span>}
              </>
            ),
          },
          { title: t("fees.amount"), cell: (p) => money(p.amount) },
          { title: t("onlinePay.time"), cell: (p) => dates.long(p.paid_at ?? p.started_at) },
          {
            title: t("onlinePay.state"),
            cell: (p) => (
              <>
                {t(`onlinePay.states.${p.status}`)}
                <span className="hint">{details(p)}</span>
                {p.receipt_id && <Link to={`/fees/receipts/${p.receipt_id}`}>{t("fees.receiptNumber", { number: p.receipt_number })}</Link>}
                {p.status !== "confirmed" && (
                  <Button
                    kind="quiet"
                    isPending={check.pending}
                    aria-label={t("onlinePay.checkNamed", { name: p.full_name, amount: money(p.amount) })}
                    onPress={() => void check.run(p.attempt_id)}
                  >
                    {t("onlinePay.check")}
                  </Button>
                )}
              </>
            ),
          },
        ]}
      />
    </Section>
  );
}

function Problems({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const { can } = usePermissions();
  const [status, setStatus] = useState<"open" | "done">("open");
  const [closing, setClosing] = useState<PaymentProblem | null>(null);
  const pages = usePages([PAYMENTS, "problems", schoolId, status], (cursor) =>
    send(
      api.GET("/schools/{school_id}/payment-problems", {
        params: { path: { school_id: schoolId }, query: { status, ...(cursor ? { cursor } : {}) } },
      }),
    ),
  );
  return (
    <Section title={t("onlinePay.problems.title")}>
      <p className="hint">{t("onlinePay.problems.text")}</p>
      <SelectField
        label={t("onlinePay.problems.show")}
        value={status}
        onChange={(e) => setStatus(e.target.value as "open")}
        options={(["open", "done"] as const).map((s) => ({ value: s, label: t(`onlinePay.problems.${s}`) }))}
      />
      <Table
        label={t("onlinePay.problems.title")}
        pages={pages}
        rowKey={(p) => p.id}
        empty={t("onlinePay.problems.none")}
        columns={[
          {
            title: t("onlinePay.problems.what"),
            cell: (p) => (
              <>
                {t(`onlinePay.problems.kinds.${p.kind}`)}
                <span className="hint">{t(`onlinePay.problems.advice.${p.kind}`)}</span>
              </>
            ),
          },
          { title: t("fees.student"), cell: (p) => p.full_name ?? t("onlinePay.problems.unknown") },
          { title: t("fees.amount"), cell: (p) => (p.amount === null ? "" : money(p.amount)) },
          {
            title: t("onlinePay.problems.found"),
            cell: (p) => (
              <>
                {dates.day(p.found_at)}
                <span className="hint">{p.provider_number}</span>
                {p.status === "done" && (
                  <span className="hint">
                    <Status value="done" /> {[p.note, p.done_by].filter(Boolean).join(", ")}
                  </span>
                )}
                {p.status === "open" && can("fee.collect", schoolId) && (
                  <Button
                    kind="quiet"
                    aria-label={t("onlinePay.problems.closeNamed", { what: t(`onlinePay.problems.kinds.${p.kind}`), number: p.provider_number })}
                    onPress={() => setClosing(p)}
                  >
                    {t("onlinePay.problems.close")}
                  </Button>
                )}
              </>
            ),
          },
        ]}
      />
      {closing && <Close problem={closing} onClose={() => setClosing(null)} />}
    </Section>
  );
}

function Close({ problem, onClose }: { problem: PaymentProblem; onClose: () => void }) {
  const { t } = useTranslation();
  const save = useAction(
    (note: string) =>
      send(
        api.POST("/payment-problems/{problem_id}/close", {
          params: { path: { problem_id: problem.id } },
          body: { version: problem.version, note },
        }),
      ),
    { refresh: [PAYMENTS], success: t("onlinePay.problems.closed"), onDone: onClose },
  );
  return (
    <Dialog title={t("onlinePay.problems.close")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v.note ?? "")}>
        <p>{t("onlinePay.problems.closeText")}</p>
        <TextField name="note" label={t("onlinePay.problems.note")} isRequired minLength={3} maxLength={500} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("onlinePay.problems.close")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
