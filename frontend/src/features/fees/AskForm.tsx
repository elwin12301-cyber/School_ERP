import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type FeeAccount, type FeeEntry, type FeeMethod, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, CheckField, Dialog, FieldGroup, Form, Notice, SelectField, TextField } from "../../components";
import { FEES, inRupees, MethodField, MoneyField, toPaise, useConcessionKinds, useMoney, useOnce } from "./data";

export type Asked = { kind: "concession" } | { kind: "refund"; entry?: FeeEntry } | { kind: "reversal"; entry: FeeEntry };
type Props = { account: FeeAccount; asked: Asked; onClose: () => void };

/** Asks for something that a second person must approve. */
export function AskForm({ account, asked, onClose }: Props) {
  const { t } = useTranslation();
  const money = useMoney();
  const once = useOnce();
  const kinds = (useConcessionKinds(account.school_id).data ?? []).filter((k) => k.status === "active");
  const [size, setSize] = useState<"percent" | "amount">("percent");
  const [charges, setCharges] = useState<readonly string[]>(account.dues.map((d) => d.charge_id));
  const [method, setMethod] = useState<FeeMethod>("cash");
  // Money that was paid online goes back by the provider, not by the office.
  const online = asked.kind === "refund" ? asked.entry : undefined;
  const most = online ? Math.min(account.advance, Math.abs(online.amount)) : account.advance;
  const save = useAction(
    (v: Record<string, string>) => {
      const common = { kind: asked.kind, reason: v.reason ?? "" };
      const body =
        asked.kind === "reversal"
          ? { ...common, entry_id: asked.entry.id }
          : asked.kind === "refund"
            ? {
                ...common,
                amount: toPaise(v.amount),
                ...(online ? { method: "online" as const, entry_id: online.id } : { method, reference: v.reference?.trim() || null }),
              }
            : {
                ...common,
                concession_kind_id: v.concession_kind_id || null,
                charge_ids: [...charges],
                ...(size === "percent" ? { percent: Number(v.percent) } : { amount: toPaise(v.amount) }),
                later_charges: v.later === "on",
                until: v.until || null,
              };
      return send(
        api.POST("/students/{student_id}/fee-requests", {
          params: { path: { student_id: account.student_id }, ...once },
          body: { later_charges: false, ...body },
        }),
      );
    },
    { refresh: [FEES], success: t("fees.ask.done"), onDone: onClose },
  );
  const title = t(asked.kind === "reversal" ? "fees.ask.reverseTitle" : `fees.ask.${asked.kind}`);
  return (
    <Dialog title={title} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <Notice>{t("fees.ask.second")}</Notice>
        {asked.kind === "reversal" && (
          <p>
            {t(asked.entry.kind === "payment" ? "fees.ask.reversePayment" : "fees.ask.reverseOther", {
              amount: money(Math.abs(asked.entry.amount)),
              number: asked.entry.receipt_number,
            })}
          </p>
        )}
        {asked.kind === "refund" && (
          <>
            {online && <p>{t("fees.ask.returnText")}</p>}
            <MoneyField
              name="amount"
              label={t("fees.amount")}
              hint={t("fees.ask.refundHint", { amount: money(most) })}
              defaultValue={inRupees(most)}
              isRequired
            />
            {!online && <MethodField value={method} onChange={setMethod} />}
            {!online && method !== "cash" && <TextField name="reference" label={t(`fees.references.${method}`)} isRequired maxLength={60} />}
          </>
        )}
        {asked.kind === "concession" &&
          (kinds.length ? (
            <>
              <SelectField
                name="concession_kind_id"
                label={t("fees.ask.kind")}
                options={kinds.map((k) => ({ value: k.id, label: k.name }))}
              />
              <SelectField
                label={t("fees.ask.size")}
                value={size}
                onChange={(e) => setSize(e.target.value as "percent")}
                options={(["percent", "amount"] as const).map((s) => ({ value: s, label: t(`fees.ask.sizes.${s}`) }))}
              />
              {size === "percent" ? (
                <TextField name="percent" label={t("fees.ask.percent")} inputMode="decimal" pattern="[0-9]{1,3}(\.[0-9]{1,2})?" isRequired />
              ) : (
                <MoneyField name="amount" label={t("fees.ask.each")} hint={t("fees.amountHint")} isRequired />
              )}
              <FieldGroup legend={t("fees.ask.charges")} errorName="charge_ids" columns={false}>
                {account.dues.map((d) => (
                  <CheckField
                    key={d.charge_id}
                    label={[d.fee_head, d.instalment, money(d.amount)].filter(Boolean).join(", ")}
                    isSelected={charges.includes(d.charge_id)}
                    onChange={(on) => setCharges(on ? [...charges, d.charge_id] : charges.filter((c) => c !== d.charge_id))}
                  />
                ))}
              </FieldGroup>
              <CheckField name="later" label={t("fees.ask.later")} />
              <TextField name="until" type="date" label={t("fees.ask.until")} />
            </>
          ) : (
            <Notice>{t("fees.ask.noKinds")}</Notice>
          ))}
        <TextField name="reason" label={t("common.reason")} isRequired minLength={3} maxLength={500} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending} isDisabled={asked.kind === "concession" && !kinds.length}>
            {t("fees.ask.send")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
