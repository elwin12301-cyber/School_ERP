import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import { api, type FamilyChild, type FamilyPayment, send } from "../../api/client";
import { Button, LinkButton, Notice } from "../../components";
import { Loaded } from "../academics/data";
import { useMoney } from "../fees/data";
import { ChildPage, FAMILY, WithChild } from "./data";

const SOON = 4_000;
const LATER = 30_000;

/**
 * One payment: the way to the provider, and what became of it. Coming back proves nothing, so the
 * page asks the server, which asks the provider (FR-018).
 */
export function PaymentPage() {
  return <WithChild>{(child) => <One child={child} />}</WithChild>;
}

function One({ child }: { child: FamilyChild }) {
  const { t } = useTranslation();
  const { payment: id = "" } = useParams();
  const query = useQuery({
    queryKey: [FAMILY, "payment", child.student_id, id],
    queryFn: () =>
      send(
        api.GET("/family/children/{student_id}/payments/{attempt_id}", {
          params: { path: { student_id: child.student_id, attempt_id: id } },
        }),
      ),
    refetchInterval: ({ state }) => {
      if (state.data?.status !== "started") return false;
      if (state.data.checkout) return state.dataUpdateCount < 5 && SOON; // nothing was paid, it seems
      return state.dataUpdateCount < 15 ? SOON : LATER;
    },
  });
  return (
    <ChildPage child={child} title={t("family.pay.title")}>
      <Loaded query={query}>{(payment) => <State payment={payment} child={child} />}</Loaded>
    </ChildPage>
  );
}

function State({ payment, child }: { payment: FamilyPayment; child: FamilyChild }) {
  const { t } = useTranslation();
  const money = useMoney();
  const amount = money(payment.amount);
  const fees = `/family/${child.student_id}/fees`;
  const toFees = <LinkButton to={fees}>{t("fees.back")}</LinkButton>;
  if (payment.status === "confirmed") {
    return (
      <>
        <Notice kind="success">
          <p role="status">{t("family.pay.paid", { amount })}</p>
        </Notice>
        <div className="actions">
          {payment.receipt_id && (
            <LinkButton kind="primary" to={`/family/${child.student_id}/receipts/${payment.receipt_id}`}>
              {t("family.pay.receipt")}
            </LinkButton>
          )}
          {toFees}
        </div>
      </>
    );
  }
  if (payment.status === "started") {
    if (payment.checkout) return <Leave checkout={payment.checkout} amount={amount} back={toFees} />;
    return (
      <>
        <Notice>
          <p role="status">{t("family.pay.checking", { amount })}</p>
          <p>{t("family.pay.checkingHint")}</p>
        </Notice>
        <div className="actions">{toFees}</div>
      </>
    );
  }
  return (
    <>
      <Notice kind="error">
        <p>{t(payment.status === "failed" ? "family.pay.failed" : "family.pay.expired", { amount })}</p>
        <p>{t("family.pay.failedHint")}</p>
      </Notice>
      <div className="actions">
        <LinkButton kind="primary" to={`/family/pay/${child.student_id}`}>
          {t("common.tryAgain")}
        </LinkButton>
        {toFees}
      </div>
    </>
  );
}

type LeaveProps = { checkout: NonNullable<FamilyPayment["checkout"]>; amount: string; back: ReactNode };

/** Sends the browser to the provider's own page, at once if the guardian has just chosen to pay. */
export function Leave({ checkout, amount, back }: LeaveProps) {
  const { t } = useTranslation();
  const form = useRef<HTMLFormElement>(null);
  useEffect(() => {
    if (!new URLSearchParams(window.location.search).has("go")) return;
    // Taken away first, so that the Back button does not send the family to the provider again.
    window.history.replaceState(window.history.state, "", window.location.pathname);
    form.current?.submit();
  }, []);
  return (
    <>
      <Notice>{t("family.pay.notPaid", { amount })}</Notice>
      <form ref={form} method="post" action={checkout.address}>
        {Object.entries(checkout.fields).map(([name, value]) => (
          <input key={name} type="hidden" name={name} value={value} />
        ))}
      </form>
      <div className="actions">
        <Button kind="primary" onPress={() => window.location.assign("?go")}>
          {t("family.pay.continue")}
        </Button>
        {back}
      </div>
    </>
  );
}
