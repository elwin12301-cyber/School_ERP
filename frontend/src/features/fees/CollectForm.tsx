import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";

import { api, type FeeAccount, type FeeMethod, send } from "../../api/client";
import { useAction, useAnnounce } from "../../app/actions";
import { today, useDates } from "../../app/dates";
import { Button, CheckField, Dialog, FieldGroup, Form, Notice, TextField } from "../../components";
import { FEES, inRupees, MethodField, MoneyField, toPaise, useMoney, useOnce } from "./data";
import { useFind } from "./FeesPage";

const wanted = (account: FeeAccount) =>
  Math.max(account.overdue || (account.dues[0]?.left ?? 0), 0) +
  account.dues.filter((d) => d.overdue).reduce((sum, d) => sum + d.late_fee, 0);

/** Money for one student, or for brothers and sisters together. */
export function CollectForm({ account, onClose }: { account: FeeAccount; onClose: () => void }) {
  const { t } = useTranslation();
  const money = useMoney();
  const navigate = useNavigate();
  const announce = useAnnounce();
  const once = useOnce();
  const [people, setPeople] = useState([account]);
  const [amounts, setAmounts] = useState<Record<string, string>>({ [account.student_id]: inRupees(wanted(account)) });
  const [method, setMethod] = useState<FeeMethod>("cash");
  const [chosen, setChosen] = useState<Record<string, boolean>>({});
  const [choosing, setChoosing] = useState(false);
  const [late, setLate] = useState(true);
  const [reason, setReason] = useState("");
  const total = people.reduce((sum, p) => sum + (toPaise(amounts[p.student_id]) ?? 0), 0);
  const suggested = people.flatMap((p) => p.dues).filter((d) => d.late_fee > 0);

  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/fee-payments", {
          params: once,
          body: {
            method,
            received_on: v.received_on ?? "",
            reference: v.reference?.trim() || null,
            bank: v.bank?.trim() || null,
            instrument_date: v.instrument_date || null,
            payer: v.payer?.trim() || null,
            payments: people.map((p) => {
              const amount = toPaise(amounts[p.student_id]) ?? 0;
              const fees = late ? p.dues.filter((d) => d.late_fee > 0) : [];
              let left = amount - fees.reduce((sum, d) => sum + d.late_fee, 0);
              const allocations = p.dues
                .filter((d) => chosen[d.charge_id])
                .map((d) => {
                  const part = Math.min(d.left, Math.max(left, 0));
                  left -= part;
                  return { charge_id: d.charge_id, amount: part };
                })
                .filter((a) => a.amount > 0);
              return {
                student_id: p.student_id,
                amount,
                balance_seen: p.balance,
                ...(choosing && allocations.length ? { allocations } : {}),
                ...(fees.length ? { late_fees: fees.map((d) => ({ charge_id: d.charge_id, amount: d.late_fee })) } : {}),
                late_fee_left_out: !late && reason ? reason : null,
              };
            }),
          },
        }),
      ),
    {
      refresh: [FEES],
      onDone: (receipts) => {
        announce(t("fees.collect.done", { number: receipts.map((r) => r.number).join(", ") }));
        void navigate(`/fees/receipts/${receipts.map((r) => r.id).join(",")}`);
      },
    },
  );
  return (
    <Dialog title={t("fees.collect.title")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        {people.map((p) => (
          <MoneyField
            key={p.student_id}
            label={people.length > 1 ? t("fees.collect.amountFor", { name: p.full_name }) : t("fees.amount")}
            hint={t("fees.collect.owes", { balance: money(p.balance), overdue: money(p.overdue) })}
            value={amounts[p.student_id] ?? ""}
            onChange={(value) => setAmounts({ ...amounts, [p.student_id]: value })}
            isRequired
          />
        ))}
        {suggested.length > 0 && (
          <>
            <CheckField
              label={t("fees.collect.lateFee", { amount: money(suggested.reduce((s, d) => s + d.late_fee, 0)) })}
              isSelected={late}
              onChange={setLate}
            />
            {!late && (
              <TextField
                label={t("fees.collect.lateReason")}
                value={reason}
                onChange={setReason}
                isRequired
                minLength={3}
                maxLength={500}
              />
            )}
          </>
        )}
        <MethodField value={method} onChange={setMethod} />
        {method !== "cash" && (
          <TextField name="reference" label={t(`fees.references.${method}`)} isRequired maxLength={60} />
        )}
        {method === "cheque" && (
          <>
            <TextField name="bank" label={t("fees.bank")} maxLength={60} />
            <TextField name="instrument_date" type="date" label={t("fees.chequeDate")} />
          </>
        )}
        <TextField name="received_on" type="date" label={t("fees.receivedOn")} defaultValue={today()} isRequired />
        <TextField name="payer" label={t("fees.payer")} maxLength={200} />
        <CheckField label={t("fees.collect.choose")} hint={t("fees.collect.chooseHint")} isSelected={choosing} onChange={setChoosing} />
        {choosing && people.map((p) => <Choose key={p.student_id} account={p} chosen={chosen} onChange={setChosen} several={people.length > 1} />)}
        <AddPerson
          known={people.map((p) => p.student_id)}
          onAdd={(found) => {
            setPeople([...people, found]);
            setAmounts({ ...amounts, [found.student_id]: inRupees(wanted(found)) });
          }}
        />
        {people.length > 1 && <Notice>{t("fees.collect.total", { amount: money(total) })}</Notice>}
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("fees.collect.save", { amount: money(total) })}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

type ChooseProps = {
  account: FeeAccount;
  chosen: Record<string, boolean>;
  several: boolean;
  onChange: (chosen: Record<string, boolean>) => void;
};

function Choose({ account, chosen, several, onChange }: ChooseProps) {
  const { t } = useTranslation();
  const money = useMoney();
  const dates = useDates();
  return (
    <FieldGroup legend={several ? account.full_name : t("fees.dues")} errorName="allocations" columns={false}>
      {account.dues.map((d) => (
        <CheckField
          key={d.charge_id}
          label={[d.fee_head, d.instalment, money(d.left)].filter(Boolean).join(", ")}
          hint={t("fees.dueOn", { date: dates.date(d.due_on) })}
          isSelected={chosen[d.charge_id] ?? false}
          onChange={(on) => onChange({ ...chosen, [d.charge_id]: on })}
        />
      ))}
    </FieldGroup>
  );
}

/** Brothers and sisters are found by name or by the guardian's phone number. */
function AddPerson({ known, onAdd }: { known: string[]; onAdd: (account: FeeAccount) => void }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const { rows, search, clear } = useFind();
  const load = useAction(
    (student_id: string) => send(api.GET("/students/{student_id}/fees", { params: { path: { student_id } } })),
    {
      onDone: (account) => {
        onAdd(account);
        setOpen(false);
        setText("");
        clear();
      },
    },
  );
  if (!open) {
    return (
      <div>
        <Button onPress={() => setOpen(true)}>{t("fees.collect.addChild")}</Button>
      </div>
    );
  }
  return (
    <FieldGroup legend={t("fees.collect.addChild")} errorName="payments" columns={false}>
      <TextField label={t("students.find")} hint={t("students.findHint")} type="search" value={text} onChange={setText} />
      <div>
        <Button isPending={search.pending} isDisabled={text.trim().length < 2} onPress={() => void search.run(text.trim())}>
          {t("common.search")}
        </Button>
      </div>
      <ul className="plain">
        {rows
          ?.filter((s) => !known.includes(s.id))
          .map((s) => (
            <li key={s.id}>
              <span>
                {s.full_name} <span className="hint">{s.admission_number}</span>
              </span>
              <Button aria-label={t("students.useNamed", { name: s.full_name })} onPress={() => void load.run(s.id)}>
                {t("students.use")}
              </Button>
            </li>
          ))}
      </ul>
    </FieldGroup>
  );
}
