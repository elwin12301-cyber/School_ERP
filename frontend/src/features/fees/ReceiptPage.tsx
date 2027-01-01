import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import { api, type FeeReceipt, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, LinkButton, Notice, Page } from "../../components";
import { Loaded } from "../academics/data";
import { useSectionName } from "../students/data";
import { FEES, useFees, useMoney } from "./data";

/** One receipt, or those of brothers and sisters who paid together. */
export function ReceiptPage() {
  const { t } = useTranslation();
  const ids = (useParams().ids ?? "").split(",");
  const query = useFees(["receipts", ...ids], () =>
    Promise.all(ids.map((receipt_id) => send(api.GET("/fee-receipts/{receipt_id}", { params: { path: { receipt_id } } })))),
  );
  const print = useAction(
    async () => {
      // Counted first, so that a second printing always says that it is a copy.
      await Promise.all(
        ids.map((receipt_id) => send(api.POST("/fee-receipts/{receipt_id}/print", { params: { path: { receipt_id } } }))),
      );
    },
    { refresh: [FEES], onDone: () => window.setTimeout(() => window.print(), 100) },
  );
  return (
    <Loaded query={query}>
      {(receipts) => (
        <Page
          title={t("fees.receipt.title", { count: receipts.length })}
          actions={
            <>
              <Button kind="primary" isPending={print.pending} onPress={() => void print.run()}>
                {t("fees.receipt.print")}
              </Button>
              <LinkButton to={`/fees/students/${receipts[0]?.student_id}`}>{t("fees.receipt.account")}</LinkButton>
              <LinkButton to="/fees">{t("fees.receipt.next")}</LinkButton>
            </>
          }
        >
          {receipts.map((r) => (
            <Receipt key={r.id} receipt={r} />
          ))}
        </Page>
      )}
    </Loaded>
  );
}

type Private = "payer" | "reference" | "cancel_reason" | "copies";
/** Families do not see who paid, or notes of staff. */
export type ShownReceipt = Omit<FeeReceipt, "id" | "student_id" | Private> & Partial<Pick<FeeReceipt, Private>>;

export function Receipt({ receipt: r }: { receipt: ShownReceipt }) {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const name = useSectionName();
  return (
    <article className="receipt" aria-label={t("fees.receiptNumber", { number: r.number })}>
      {r.cancelled && <Notice kind="error">{r.cancel_reason ? t("fees.receipt.cancelled", { reason: r.cancel_reason }) : t("fees.receipt.noLongerValid")}</Notice>}
      <header>
        <h2>{r.school_name}</h2>
        <p>
          {t("fees.receiptNumber", { number: r.number })} {(r.copies ?? 0) > 1 && <strong>{t("fees.receipt.copy")}</strong>}
        </p>
      </header>
      <dl className="details">
        {(
          [
            [t("students.name"), r.full_name],
            [t("students.number"), r.admission_number],
            [t("students.classAndSection"), r.class_name ? name({ class_name: r.class_name, section_name: r.section_name }) : ""],
            [t("fees.receivedOn"), dates.date(r.received_on)],
            [t("fees.method"), [t(`fees.methods.${r.method}`), r.reference].filter(Boolean).join(", ")],
            [t("fees.payer"), r.payer ?? ""],
          ] as const
        )
          .filter(([, value]) => value)
          .map(([term, value]) => (
            <div key={term}>
              <dt>{term}</dt>
              <dd>{value}</dd>
            </div>
          ))}
      </dl>
      <table className="sums">
        <thead>
          <tr>
            <th scope="col">{t("fees.receipt.for")}</th>
            <th scope="col">{t("fees.amount")}</th>
          </tr>
        </thead>
        <tbody>
          {r.lines.map((line, i) => (
            <tr key={i}>
              <td>{[line.fee_head, line.instalment].filter(Boolean).join(", ")}</td>
              <td>{money(line.amount)}</td>
            </tr>
          ))}
          {r.advance > 0 && (
            <tr>
              <td>{t("fees.advance")}</td>
              <td>{money(r.advance)}</td>
            </tr>
          )}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row">{t("fees.receipt.total")}</th>
            <td>
              <strong>{money(r.amount)}</strong>
            </td>
          </tr>
          <tr>
            <th scope="row">{t("fees.receipt.left")}</th>
            <td>{money(r.balance_after)}</td>
          </tr>
        </tfoot>
      </table>
      <p>{r.amount_in_words}</p>
      <p className="hint">{t("fees.receipt.by", { name: r.collected_by })}</p>
    </article>
  );
}
