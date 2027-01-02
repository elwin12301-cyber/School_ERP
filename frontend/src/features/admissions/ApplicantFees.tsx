import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type ApplicantReceipt, api, type FeeLine, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, Dialog, Form, Loading, Notice, Page, Section, SelectField, Table, TextField, usePages } from "../../components";
import { Loaded } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { useMoney } from "../fees/data";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { ADMISSIONS, useAdmissionData } from "./data";

const KINDS = ["application", "admission"] as const;
const METHODS = ["cash", "cheque", "upi", "card_machine", "bank_transfer"] as const;
type Kind = (typeof KINDS)[number];
type Paid = FeeLine["money"][number];

/** Fees of children who have applied. Once admitted, their money is in the student's account. */
export function ApplicantFees() {
  const { t } = useTranslation();
  const found = useStudentSchools("admission.fee");
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page title={t("admissions.fees.title")}>
      <SchoolChoice found={found} />
      <Refunds key={`r-${found.school.id}`} schoolId={found.school.id} />
      <Applicants key={found.school.id} schoolId={found.school.id} />
    </Page>
  );
}

function Applicants({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const money = useMoney();
  const [text, setText] = useState("");
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const pages = usePages<FeeLine>([ADMISSIONS, "fees", schoolId, q], (cursor) =>
    send(api.GET("/admissions/schools/{school_id}/fee-applications", { params: { path: { school_id: schoolId }, query: { q: q || undefined, cursor } } })),
  );
  const line = pages.data?.pages.flatMap((p) => p.items).find((l) => l.application_id === open);
  return (
    <>
      <form
        className="filters"
        role="search"
        onSubmit={(e) => {
          e.preventDefault();
          setQ(text.trim());
        }}
      >
        <TextField type="search" label={t("admissions.list.search")} value={text} onChange={setText} maxLength={200} />
        <Button type="submit">{t("admissions.list.find")}</Button>
      </form>
      <Table
        label={t("admissions.fees.title")}
        pages={pages}
        rowKey={(r) => r.application_id}
        empty={t("admissions.fees.none")}
        columns={[
          { title: t("admissions.list.number"), cell: (r) => r.number },
          { title: t("apply.child.full_name"), cell: (r) => r.full_name },
          { title: t("apply.class"), cell: (r) => r.class_name },
          {
            title: t("admissions.fees.paid"),
            cell: (r) => money(r.money.reduce((sum, m) => sum + m.amount - m.refunded, 0)),
          },
          {
            title: t("admissions.fees.action"),
            cell: (r) => (
              <Button aria-label={t("admissions.fees.openNamed", { name: r.full_name })} onPress={() => setOpen(r.application_id)}>
                {t("admissions.fees.open")}
              </Button>
            ),
          },
        ]}
      />
      {line && <FeesDialog line={line} onClose={() => setOpen(null)} />}
    </>
  );
}

function FeesDialog({ line, onClose }: { line: FeeLine; onClose: () => void }) {
  const { t } = useTranslation();
  const money = useMoney();
  const { can } = usePermissions();
  const [receipt, setReceipt] = useState<ApplicantReceipt | null>(null);
  const [returning, setReturning] = useState<Paid | null>(null);
  const show = useAction(
    (money_id: string) => send(api.GET("/applicant-money/{money_id}", { params: { path: { money_id } } })),
    { onDone: setReceipt },
  );
  if (receipt) return <ReceiptDialog receipt={receipt} onClose={() => setReceipt(null)} />;
  if (returning) return <RefundDialog paid={returning} onClose={() => setReturning(null)} />;
  const allowed: Record<Kind, boolean> = {
    application: ["received", "waiting_list", "offered", "accepted"].includes(line.state),
    admission: ["offered", "accepted"].includes(line.state),
  };
  return (
    <Dialog title={t("admissions.fees.dialog", { name: line.full_name })} onClose={onClose}>
      {KINDS.map((kind) => {
        const amount = kind === "application" ? line.application_fee : line.admission_fee;
        const paid = line.money.filter((m) => m.kind === kind);
        const held = paid.some((m) => m.amount > m.refunded);
        if (!amount && !paid.length) return null;
        return (
          <Section key={kind} title={t(`admissions.fees.kinds.${kind}`)}>
            <ul className="plain">
              {paid.map((m) => (
                <li key={m.id}>
                  <span>
                    {m.receipt_number}, {money(m.amount)}
                    {m.refunded > 0 && <span className="hint">{t("admissions.fees.returned", { amount: money(m.refunded) })}</span>}
                  </span>
                  <span className="actions">
                    <Button onPress={() => void show.run(m.id)}>{t("admissions.fees.receipt")}</Button>
                    {m.amount > m.refunded && can("fee.request") && (
                      <Button onPress={() => setReturning(m)}>{t("admissions.fees.giveBack")}</Button>
                    )}
                  </span>
                </li>
              ))}
            </ul>
            {amount && !held && allowed[kind] && <Take id={line.application_id} kind={kind} amount={amount} onTaken={setReceipt} />}
            {amount && !held && !allowed[kind] && <p className="hint">{t("admissions.fees.notYet")}</p>}
          </Section>
        );
      })}
      <div className="actions">
        <Button onPress={onClose}>{t("common.close")}</Button>
      </div>
    </Dialog>
  );
}

function Take({ id, kind, amount, onTaken }: { id: string; kind: Kind; amount: number; onTaken: (r: ApplicantReceipt) => void }) {
  const { t } = useTranslation();
  const money = useMoney();
  const [method, setMethod] = useState<(typeof METHODS)[number]>("cash");
  const [key] = useState(() => crypto.randomUUID());
  const take = useAction(
    (reference: string) => {
      const params = { path: { application_id: id }, header: { "Idempotency-Key": key } };
      const body = { kind, expected: amount, method, reference: reference || undefined };
      return send(api.POST("/admission-applications/{application_id}/payments", { params, body }));
    },
    { refresh: [ADMISSIONS], onDone: onTaken },
  );
  return (
    <Form error={take.error} onSubmit={(v) => void take.run(v.reference ?? "")} label={t(`admissions.fees.kinds.${kind}`)}>
      <SelectField
        label={t("admissions.fees.method")}
        value={method}
        onChange={(e) => setMethod(e.target.value as (typeof METHODS)[number])}
        options={METHODS.map((m) => ({ value: m, label: t(`admissions.fees.methods.${m}`) }))}
      />
      {method !== "cash" && <TextField name="reference" label={t("admissions.fees.reference")} isRequired maxLength={100} />}
      <div className="actions">
        <Button type="submit" kind="primary" isPending={take.pending}>
          {t("admissions.fees.take", { amount: money(amount) })}
        </Button>
      </div>
    </Form>
  );
}

function ReceiptDialog({ receipt, onClose }: { receipt: ApplicantReceipt; onClose: () => void }) {
  const { t } = useTranslation();
  const money = useMoney();
  const dates = useDates();
  const content = receipt.content as Record<string, string | number>;
  return (
    <Dialog title={t("admissions.fees.receiptTitle", { number: receipt.number })} onClose={onClose}>
      <p>{content.school_name}</p>
      <p>
        {content.full_name}, {content.admission_number}
      </p>
      <p>
        {money(Number(content.amount))}, {t(`admissions.fees.methods.${content.method as (typeof METHODS)[number]}`)},{" "}
        {dates.date(String(content.received_on))}
      </p>
      <p>{content.amount_in_words}</p>
      <div className="actions">
        <Button onPress={() => window.print()}>{t("apply.sent.print")}</Button>
        <Button onPress={onClose}>{t("common.close")}</Button>
      </div>
    </Dialog>
  );
}

function RefundDialog({ paid, onClose }: { paid: Paid; onClose: () => void }) {
  const { t } = useTranslation();
  const money = useMoney();
  const left = paid.amount - paid.refunded;
  const ask = useAction(
    (v: Record<string, string>) => {
      const params = { path: { money_id: paid.id } };
      const body = { amount: left, method: (v.method ?? "cash") as "cash", reason: v.reason ?? "" };
      return send(api.POST("/applicant-money/{money_id}/refunds", { params, body }));
    },
    { refresh: [ADMISSIONS], success: t("admissions.fees.asked"), onDone: onClose },
  );
  return (
    <Dialog title={t("admissions.fees.giveBack")} onClose={onClose}>
      <Form error={ask.error} onSubmit={(v) => void ask.run(v)}>
        <p>{t("admissions.fees.giveBackHint", { amount: money(left) })}</p>
        <SelectField
          name="method"
          label={t("admissions.fees.method")}
          options={(["cash", "cheque", "upi", "bank_transfer"] as const).map((m) => ({ value: m, label: t(`admissions.fees.methods.${m}`) }))}
        />
        <TextField name="reason" label={t("common.reason")} isRequired minLength={3} maxLength={500} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={ask.pending}>
            {t("admissions.fees.ask")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function Refunds({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const money = useMoney();
  const sees = can("fee.view", schoolId);
  const list = useAdmissionData(
    ["refunds", schoolId],
    () => send(api.GET("/admissions/schools/{school_id}/applicant-refunds", { params: { path: { school_id: schoolId }, query: { status: "waiting" } } })),
    sees,
  );
  const decide = useAction(
    (refund_id: string, version: number, approve: boolean) =>
      send(api.POST("/applicant-refunds/{refund_id}/decision", { params: { path: { refund_id } }, body: { version, approve } })),
    { refresh: [ADMISSIONS], success: t("admissions.saved") },
  );
  if (!sees) return null;
  return (
    <Loaded query={list}>
      {(refunds) =>
        refunds.length ? (
          <Section title={t("admissions.fees.waiting")}>
            {decide.error && <Notice kind="error">{decide.error.message}</Notice>}
            <ul className="plain">
              {refunds.map((r) => (
                <li key={r.id}>
                  <span>
                    {money(r.amount)}
                    <span className="hint">
                      {r.asked_by}: {r.reason}
                    </span>
                  </span>
                  {r.may_decide && can("fee.approve", schoolId) && (
                    <span className="actions">
                      <Button onPress={() => void decide.run(r.id, r.version, true)}>{t("admissions.fees.approve")}</Button>
                      <Button onPress={() => void decide.run(r.id, r.version, false)}>{t("admissions.fees.refuse")}</Button>
                    </span>
                  )}
                </li>
              ))}
            </ul>
          </Section>
        ) : null
      }
    </Loaded>
  );
}
