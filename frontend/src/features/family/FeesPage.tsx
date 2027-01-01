import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import type { FamilyChild, FamilyFees } from "../../api/client";
import { useDates } from "../../app/dates";
import { Details, EmptyState, LinkButton, Notice, Section, Status } from "../../components";
import { Loaded } from "../academics/data";
import { useMoney } from "../fees/data";
import { ChildPage, useFees, WithChild } from "./data";

/** What is due, what was paid, and the receipts (Story 3). */
export function FeesPage() {
  return <WithChild>{(child) => <Fees child={child} />}</WithChild>;
}

function Fees({ child }: { child: FamilyChild }) {
  const { t } = useTranslation();
  return (
    <ChildPage child={child} title={t("family.fees.title")}>
      <Loaded query={useFees(child.student_id)}>{(fees) => <Account child={child} fees={fees} />}</Loaded>
    </ChildPage>
  );
}

function Account({ child, fees }: { child: FamilyChild; fees: FamilyFees }) {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const open = fees.dues.filter((d) => d.open > 0);
  const paid = fees.dues.filter((d) => d.open === 0);
  const due = (d: FamilyFees["dues"][number]) => (
    <li key={d.id}>
      <span>
        <strong>{d.name}</strong> {d.overdue && <Status value="overdue" />}
        <span className="hint">
          {[
            t("fees.dueOn", { date: dates.date(d.due_on) }),
            d.concession > 0 && t("fees.concessionOf", { amount: money(d.concession) }),
            d.paid > 0 && t("fees.paidOf", { amount: money(d.paid) }),
          ]
            .filter(Boolean)
            .join(", ")}
        </span>
        {d.being_checked && <span className="hint">{t("family.fees.beingChecked")}</span>}
      </span>
      <span className="amounts">{money(d.open || d.amount)}</span>
    </li>
  );
  return (
    <>
      <Details
        items={[
          [t("family.fees.total"), <strong>{money(fees.open)}</strong>],
          ...(fees.advance ? [[t("fees.advance"), money(fees.advance)] as [string, string]] : []),
        ]}
      />
      {fees.online && fees.open > 0 && (
        <div className="actions">
          <LinkButton to={`/family/pay/${child.student_id}`} kind="primary">
            {t("family.pay.action")}
          </LinkButton>
        </div>
      )}
      {!fees.online && fees.open > 0 && <Notice>{t("family.fees.atOffice")}</Notice>}
      <Section title={t("fees.dues")}>
        {open.length ? <ul className="plain">{open.map(due)}</ul> : <EmptyState>{t("fees.nothingDue")}</EmptyState>}
        {paid.length > 0 && (
          <details>
            <summary>{t("family.fees.paidDues", { count: paid.length })}</summary>
            <ul className="plain">{paid.map(due)}</ul>
          </details>
        )}
      </Section>
      <Section title={t("family.fees.receipts")}>
        {fees.receipts.length ? (
          <ul className="plain">
            {fees.receipts.map((r) => (
              <li key={r.id}>
                <span>
                  <Link to={`/family/${child.student_id}/receipts/${r.id}`}>{t("fees.receiptNumber", { number: r.number })}</Link>{" "}
                  {r.cancelled && <Status value="cancelled" />}
                  <span className="hint">{[dates.date(r.on), t(`fees.methods.${r.method}`, { defaultValue: r.method })].join(", ")}</span>
                </span>
                <span className={r.cancelled ? "amounts undone" : "amounts"}>{money(r.amount)}</span>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState>{t("family.fees.noReceipts")}</EmptyState>
        )}
      </Section>
      {fees.refunds.length > 0 && (
        <Section title={t("family.fees.refunds")}>
          <ul className="plain">
            {fees.refunds.map((r, i) => (
              <li key={i}>
                <span>
                  {t(`family.fees.refundStates.${r.status}`)}
                  <span className="hint">{dates.date(r.on)}</span>
                </span>
                <span className="amounts">{money(r.amount)}</span>
              </li>
            ))}
          </ul>
        </Section>
      )}
    </>
  );
}
