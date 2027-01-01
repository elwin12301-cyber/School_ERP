import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type FamilyChild, type FamilyFees, type FamilyPayment, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, CheckField, Details, EmptyState, FieldGroup, Form, Notice } from "../../components";
import { Loaded } from "../academics/data";
import { inRupees, MoneyField, toPaise, useMoney } from "../fees/data";
import { ChildPage, useFees, WithChild } from "./data";

/** Choose what to pay (Story 4). The exact amount, child and school are shown before the provider. */
export function PayPage() {
  return <WithChild>{(child) => <Pay child={child} />}</WithChild>;
}

function Pay({ child }: { child: FamilyChild }) {
  const { t } = useTranslation();
  return (
    <ChildPage child={child} title={t("family.pay.title")}>
      <Loaded query={useFees(child.student_id)}>{(fees) => <Choose child={child} fees={fees} />}</Loaded>
    </ChildPage>
  );
}

/** Opens the page again from the server, because only there may the browser go to the provider. */
function leave(payment: FamilyPayment) {
  window.location.assign(`/family/pay/${payment.student_id}/${payment.id}?go`);
}

function Choose({ child, fees }: { child: FamilyChild; fees: FamilyFees }) {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const open = fees.dues.filter((d) => d.open > 0);
  const late = open.filter((d) => d.overdue);
  const [chosen, setChosen] = useState<readonly string[]>((late.length ? late : open.slice(0, 1)).map((d) => d.id));
  const [part, setPart] = useState(false);
  const [text, setText] = useState("");
  const ids = open.filter((d) => chosen.includes(d.id)).map((d) => d.id);
  const total = open.filter((d) => chosen.includes(d.id)).reduce((sum, d) => sum + d.open, 0);
  const amount = part ? toPaise(text) : total;
  // A lost answer finds the same payment again. Another choice is another payment.
  const keys = useRef(new Map<string, string>());
  const keyFor = (again: boolean) => {
    const wanted = JSON.stringify([ids, total, amount, again]);
    const key = keys.current.get(wanted) ?? crypto.randomUUID();
    keys.current.set(wanted, key);
    return key;
  };
  const start = useAction(
    (again: boolean) =>
      send(
        api.POST("/family/children/{student_id}/payments", {
          params: { path: { student_id: child.student_id }, header: { "Idempotency-Key": keyFor(again) } },
          body: { due_ids: ids, expected: total, again, ...(part ? { amount } : {}) },
        }),
      ),
    { refresh: [], onDone: leave },
  );
  if (!fees.online) return <Notice>{t("family.fees.atOffice")}</Notice>;
  if (!open.length) return <EmptyState>{t("fees.nothingDue")}</EmptyState>;
  const running = start.error?.code === "payment_running";
  return (
    <Form error={start.error} onSubmit={() => void start.run(false)}>
      <FieldGroup legend={t("family.pay.choose")} errorName="due_ids" columns={false}>
        {open.map((d) => (
          <CheckField
            key={d.id}
            label={`${d.name}: ${money(d.open)}`}
            hint={[t("fees.dueOn", { date: dates.date(d.due_on) }), d.overdue && t("status.overdue"), d.being_checked && t("family.fees.beingChecked")]
              .filter(Boolean)
              .join(", ")}
            isSelected={chosen.includes(d.id)}
            onChange={(on) => setChosen(on ? [...chosen, d.id] : chosen.filter((x) => x !== d.id))}
          />
        ))}
      </FieldGroup>
      {fees.lowest_amount !== null && total > fees.lowest_amount && (
        <>
          <CheckField
            label={t("family.pay.part")}
            isSelected={part}
            onChange={(on) => {
              setPart(on);
              setText(inRupees(total));
            }}
          />
          {part && (
            <MoneyField
              name="amount"
              label={t("fees.amount")}
              hint={t("family.pay.between", { lowest: money(fees.lowest_amount), total: money(total) })}
              value={text}
              onChange={setText}
              isRequired
            />
          )}
        </>
      )}
      <Details
        items={[
          [t("family.pay.for"), child.full_name],
          [t("family.pay.to"), child.school_name],
          [t("family.pay.amount"), <strong className="total">{money(amount ?? 0)}</strong>],
        ]}
      />
      <p className="hint">{t("family.pay.next")}</p>
      <div className="actions">
        <Button type="submit" kind="primary" isPending={start.pending} isDisabled={!ids.length || !amount}>
          {t("family.pay.go", { amount: money(amount ?? 0) })}
        </Button>
        {running && (
          <Button isPending={start.pending} onPress={() => void start.run(true)}>
            {t("family.pay.again")}
          </Button>
        )}
      </div>
    </Form>
  );
}
