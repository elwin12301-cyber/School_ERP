import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type AdmissionDocument, type MyApplication, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, ConfirmDialog, Details, Notice, Page, Section } from "../../components";
import { useMoney } from "../fees/data";
import { fileBody } from "./data";
import { FileForm } from "./FileForm";

type Props = { now: MyApplication; onChange: (now: MyApplication) => void; onLeave: () => void };

const ONGOING = ["received", "missing", "checking", "waiting_list", "offer", "accepted"];

export function MyApplicationView({ now, onChange, onLeave }: Props) {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const [withdrawing, setWithdrawing] = useState(false);
  const add = useAction(
    (kind: AdmissionDocument, file: File) => send(api.POST("/apply/application/documents", fileBody(kind, file))),
    { success: t("apply.files.added"), onDone: onChange },
  );
  const withdraw = useAction(() => send(api.POST("/apply/application/withdraw")), {
    onDone: (answer) => {
      setWithdrawing(false);
      onChange(answer);
    },
  });
  const [answering, setAnswering] = useState<boolean | null>(null);
  const answer = useAction((accept: boolean) => send(api.POST("/apply/application/offer", { body: { accept } })), {
    onDone: (next) => {
      setAnswering(null);
      onChange(next);
    },
  });
  // A lost answer finds the same payment again.
  const keys = useRef(new Map<string, string>());
  const pay = useAction(
    (kind: "application" | "admission", expected: number) => {
      const key = keys.current.get(kind) ?? crypto.randomUUID();
      keys.current.set(kind, key);
      return send(api.POST("/apply/application/payments", { params: { header: { "Idempotency-Key": key } }, body: { kind, expected } }));
    },
    // The page is opened again from the server, because only there may the browser go to the provider.
    { refresh: [], onDone: (payment) => window.location.assign(`/admissions/pay/${payment.id}?go`) },
  );
  const leave = useAction(() => send(api.POST("/apply/close")), { onDone: onLeave });
  const ongoing = ONGOING.includes(now.state);
  return (
    <Page title={t("apply.mine.title", { number: now.number })} actions={<Button onPress={() => void leave.run()}>{t("apply.mine.leave")}</Button>}>
      <Notice>
        <p>{t(`apply.states.${now.state}`)}</p>
      </Notice>
      <Details
        items={[
          [t("apply.child.full_name"), now.full_name],
          [t("apply.school"), now.school_name],
          [t("apply.class"), now.class_name],
          ...(now.offer_last_day ? [[t("apply.mine.answerBy"), dates.date(now.offer_last_day)] as [string, string]] : []),
        ]}
      />
      {now.state === "offer" && (
        <div className="actions">
          <Button kind="primary" onPress={() => setAnswering(true)}>
            {t("apply.mine.accept")}
          </Button>
          <Button onPress={() => setAnswering(false)}>{t("apply.mine.decline")}</Button>
        </div>
      )}
      {answering !== null && (
        <ConfirmDialog
          title={t(answering ? "apply.mine.accept" : "apply.mine.decline")}
          action={t(answering ? "apply.mine.accept" : "apply.mine.decline")}
          danger={!answering}
          pending={answer.pending}
          error={answer.error}
          onConfirm={() => void answer.run(answering)}
          onClose={() => setAnswering(null)}
        >
          <p>{t(answering ? "apply.mine.acceptHint" : "apply.mine.declineHint")}</p>
        </ConfirmDialog>
      )}
      {(now.missing.length > 0 || now.requests.length > 0) && ongoing && (
        <Section title={t("apply.mine.missing")}>
          <ul>
            {now.missing.map((kind) => (
              <li key={kind}>{t(`admissions.documents.${kind}`)}</li>
            ))}
            {now.requests.map((r, i) => (
              <li key={i}>{[t(`admissions.documents.${r.kind}`), r.note].filter(Boolean).join(": ")}</li>
            ))}
          </ul>
        </Section>
      )}
      {now.steps.length > 0 && ongoing && (
        <Section title={t("admissions.steps.title")}>
          <ul className="plain">
            {now.steps.map((s) => (
              <li key={`${s.kind}-${s.on}-${s.starts_at}`}>
                <span>
                  {t(`admissions.steps.kinds.${s.kind}`)}, {dates.date(s.on)}, {s.starts_at}
                  <span className="hint">{s.place}</span>
                  {s.bring && <span className="hint">{t("admissions.steps.toBring", { what: s.bring })}</span>}
                </span>
              </li>
            ))}
          </ul>
          <div>
            <Button onPress={() => window.print()}>{t("apply.sent.print")}</Button>
          </div>
        </Section>
      )}
      <Section title={t("apply.files.title")}>
        {now.documents.length > 0 && (
          <ul className="plain">
            {now.documents.map((d) => (
              <li key={d.id}>
                <span>{t(`admissions.documents.${d.kind}`)}</span>
                <span className="hint">{t(d.checked ? "apply.files.checked" : "apply.files.received")}</span>
              </li>
            ))}
          </ul>
        )}
        {ongoing && <FileForm key={now.documents.length} first={now.missing[0]} pending={add.pending} error={add.error} onAdd={(k, f) => void add.run(k, f)} />}
      </Section>
      {now.fees.length > 0 && ongoing && (
        <Section title={t("apply.mine.fees")}>
          <ul className="plain">
            {now.fees.map((f) => (
              <li key={f.kind}>
                <span>
                  {f.name}
                  {f.receipt_number && <span className="hint">{t("apply.mine.receipt", { number: f.receipt_number })}</span>}
                </span>
                {f.paid >= f.amount ? (
                  <span>{t("apply.mine.paid")}</span>
                ) : now.online ? (
                  <Button kind="primary" isPending={pay.pending} onPress={() => void pay.run(f.kind, f.amount)}>
                    {t("apply.mine.pay", { amount: money(f.amount) })}
                  </Button>
                ) : (
                  <span>{money(f.amount - f.paid)}</span>
                )}
              </li>
            ))}
          </ul>
          {pay.error && <Notice kind="error">{pay.error.message}</Notice>}
          {!now.online && now.fees.some((f) => f.paid < f.amount) && <p className="hint">{t("apply.mine.payAtOffice")}</p>}
        </Section>
      )}
      {ongoing && (
        <div>
          <Button kind="quiet" onPress={() => setWithdrawing(true)}>
            {t("apply.mine.withdraw")}
          </Button>
        </div>
      )}
      {withdrawing && (
        <ConfirmDialog
          title={t("apply.mine.withdraw")}
          action={t("apply.mine.withdraw")}
          danger
          pending={withdraw.pending}
          error={withdraw.error}
          onConfirm={() => void withdraw.run()}
          onClose={() => setWithdrawing(false)}
        >
          <p>{t("apply.mine.withdrawHint")}</p>
        </ConfirmDialog>
      )}
    </Page>
  );
}
