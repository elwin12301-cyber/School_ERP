import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";

import { api, send, type SettlementDetail } from "../../api/client";
import { useDates } from "../../app/dates";
import { Details, LinkButton, Loading, Notice, Page, Section, Table, usePages } from "../../components";
import { Loaded } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { useMoney } from "../fees/data";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { PAYMENTS, usePayments } from "./data";

/** Transfers from the provider to the school's bank, compared with the accounts (Story 5). */
export function SettlementsPage() {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const found = useStudentSchools("payment.view");
  const id = found.school?.id ?? "";
  const pages = usePages([PAYMENTS, "settlements", id], (cursor) =>
    id
      ? send(api.GET("/schools/{school_id}/settlements", { params: { path: { school_id: id }, query: cursor ? { cursor } : {} } }))
      : Promise.resolve({ items: [], next_cursor: null }),
  );
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page title={t("onlinePay.settlements.title")} actions={<LinkButton to={`/fees/online?school=${id}`}>{t("onlinePay.back")}</LinkButton>}>
      <SchoolChoice found={found} />
      <p className="hint">{t("onlinePay.settlements.text")}</p>
      <Table
        label={t("onlinePay.settlements.title")}
        pages={pages}
        rowKey={(s) => s.id}
        empty={t("onlinePay.settlements.none")}
        columns={[
          {
            title: t("onlinePay.settlements.day"),
            cell: (s) => (
              <>
                <Link to={`/fees/online/settlements/${s.id}`}>{dates.date(s.on)}</Link>
                {s.bank_reference && <span className="hint">{s.bank_reference}</span>}
              </>
            ),
          },
          { title: t("onlinePay.settlements.amount"), cell: (s) => <strong>{money(s.amount)}</strong> },
          { title: t("onlinePay.settlements.charges"), cell: (s) => money(s.charges + s.tax) },
          {
            title: t("onlinePay.problems.title"),
            cell: (s) => (s.problems ? t("onlinePay.settlements.problems", { count: s.problems }) : t("onlinePay.settlements.fits")),
          },
        ]}
      />
    </Page>
  );
}

export function SettlementPage() {
  const { id = "" } = useParams();
  const query = usePayments(["settlement", id], () =>
    send(api.GET("/settlements/{settlement_id}", { params: { path: { settlement_id: id } } })),
  );
  return <Loaded query={query}>{(found) => <Detail found={found} />}</Loaded>;
}

function Detail({ found }: { found: SettlementDetail }) {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const { settlement: s, lines } = found;
  const other = lines.filter((n) => n.kind === "other").reduce((sum, n) => sum + n.amount, 0);
  return (
    <Page
      title={t("onlinePay.settlements.of", { date: dates.date(s.on) })}
      actions={<LinkButton to="/fees/online/settlements">{t("onlinePay.settlements.all")}</LinkButton>}
    >
      {s.problems > 0 && (
        <Notice kind="error">
          <p>{t("onlinePay.settlements.problems", { count: s.problems })}</p>
          <LinkButton to="/fees/online">{t("onlinePay.problems.title")}</LinkButton>
        </Notice>
      )}
      <Details
        items={[
          [t("onlinePay.settlements.payments"), money(s.payments)],
          [t("onlinePay.settlements.refunds"), money(0 - s.refunds)],
          [t("onlinePay.settlements.charge"), money(0 - s.charges)],
          [t("onlinePay.settlements.tax"), money(0 - s.tax)],
          ...(other ? [[t("onlinePay.settlements.other"), money(other)] as [string, string]] : []),
          [t("onlinePay.settlements.amount"), <strong>{money(s.amount)}</strong>],
          [t("onlinePay.settlements.reference"), s.bank_reference ?? ""],
        ]}
      />
      <Section title={t("onlinePay.settlements.lines")}>
        <ul className="plain">
          {lines.map((n) => (
            <li key={`${n.kind}-${n.provider_number}`}>
              <span>
                {n.student_id ? <Link to={`/fees/students/${n.student_id}`}>{n.full_name}</Link> : n.full_name ?? t(n.matched ? "onlinePay.problems.unknown" : "onlinePay.settlements.unmatched")}
                <span className="hint">
                  {[t(`onlinePay.settlements.kinds.${n.kind}`), n.receipt_number && t("fees.receiptNumber", { number: n.receipt_number }), n.provider_number]
                    .filter(Boolean)
                    .join(", ")}
                </span>
              </span>
              <span className="amounts">
                <strong>{money(n.amount)}</strong>
                {n.charge + n.tax !== 0 && <span className="hint">{t("onlinePay.settlements.less", { amount: money(n.charge + n.tax) })}</span>}
              </span>
            </li>
          ))}
        </ul>
      </Section>
    </Page>
  );
}
