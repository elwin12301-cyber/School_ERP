import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import { api, type ApplicantPayment, send } from "../../api/client";
import { LinkButton, Notice, Page } from "../../components";
import { Loaded } from "../academics/data";
import { Leave } from "../family/PaymentPage";
import { useMoney } from "../fees/data";
import { ApplyShell } from "./ApplyShell";

const SOON = 4_000;
const LATER = 30_000;

/** One payment of an applicant. The server asks the provider what became of it. */
export function ApplicantPaymentPage() {
  const { t } = useTranslation();
  const { payment: id = "" } = useParams();
  const query = useQuery({
    queryKey: ["apply", "payment", id],
    queryFn: () => send(api.GET("/apply/application/payments/{attempt_id}", { params: { path: { attempt_id: id } } })),
    refetchInterval: ({ state }) => {
      if (state.data?.status !== "started") return false;
      if (state.data.checkout) return state.dataUpdateCount < 5 && SOON;
      return state.dataUpdateCount < 15 ? SOON : LATER;
    },
  });
  return (
    <ApplyShell>
      <Page title={t("family.pay.title")}>
        <Loaded query={query}>{(payment) => <State payment={payment} />}</Loaded>
      </Page>
    </ApplyShell>
  );
}

function State({ payment }: { payment: ApplicantPayment }) {
  const { t } = useTranslation();
  const money = useMoney();
  const amount = money(payment.amount);
  const back = <LinkButton to="/admissions">{t("apply.mine.back")}</LinkButton>;
  if (payment.status === "confirmed") {
    return (
      <>
        <Notice kind="success">
          <p role="status">{t("family.pay.paid", { amount })}</p>
          {payment.receipt_number && <p>{t("apply.mine.receipt", { number: payment.receipt_number })}</p>}
        </Notice>
        <div className="actions">{back}</div>
      </>
    );
  }
  if (payment.status === "started") {
    if (payment.checkout) return <Leave checkout={payment.checkout} amount={amount} back={back} />;
    return (
      <>
        <Notice>
          <p role="status">{t("family.pay.checking", { amount })}</p>
          <p>{t("family.pay.checkingHint")}</p>
        </Notice>
        <div className="actions">{back}</div>
      </>
    );
  }
  return (
    <>
      <Notice kind="error">
        <p>{t(payment.status === "failed" ? "family.pay.failed" : "family.pay.expired", { amount })}</p>
        <p>{t("family.pay.failedHint")}</p>
      </Notice>
      <div className="actions">{back}</div>
    </>
  );
}
