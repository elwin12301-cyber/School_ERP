import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";

import { api, type FeeAccount, type FeeEntry, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { today, useDates } from "../../app/dates";
import {
  Button,
  CheckField,
  Details,
  Dialog,
  EmptyState,
  FieldGroup,
  Form,
  LinkButton,
  Notice,
  Page,
  Section,
  SelectField,
  Status,
  TextField,
} from "../../components";
import { Loaded, useYears } from "../academics/data";
import { useSectionName } from "../students/data";
import { type Asked, AskForm } from "./AskForm";
import { CollectForm } from "./CollectForm";
import { FEES, MoneyField, toPaise, useAccount, useFeeHeads, useFees, useFeeSettings, useMoney, useOnce } from "./data";

export function AccountPage() {
  const { id = "" } = useParams();
  return <Loaded query={useAccount(id)}>{(account) => <Account account={account} />}</Loaded>;
}

type Asking =
  | { kind: "collect" | "advance" | "charge" | "optional" | "call" }
  | { kind: "ask"; asked: Asked }
  | { kind: "cheque"; entry: FeeEntry }
  | null;

function Account({ account }: { account: FeeAccount }) {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const name = useSectionName();
  const [asking, setAsking] = useState<Asking>(null);
  const close = () => setAsking(null);
  const collects = account.can.includes("collect");
  const asks = account.can.includes("ask");
  const ask = (asked: Asked) => setAsking({ kind: "ask", asked });
  return (
    <Page
      title={t("fees.of", { name: account.full_name })}
      actions={
        <>
          <LinkButton to="/fees">{t("fees.back")}</LinkButton>
          <LinkButton to={`/students/${account.student_id}`}>{t("fees.student")}</LinkButton>
        </>
      }
    >
      <Details
        items={[
          [t("students.number"), account.admission_number],
          [
            t("students.classAndSection"),
            account.class_name ? name({ class_name: account.class_name, section_name: account.section_name }) : t("students.noPlace"),
          ],
          [t("fees.balance"), <strong>{money(account.balance)}</strong>],
          [t("fees.overdueAmount"), money(account.overdue)],
          ...(account.advance ? [[t("fees.advance"), money(account.advance)] as [string, string]] : []),
        ]}
      />
      {account.waiting_requests > 0 && <Notice>{t("fees.waiting", { count: account.waiting_requests })}</Notice>}
      <div className="actions">
        {collects && (
          <Button kind="primary" onPress={() => setAsking({ kind: "collect" })}>
            {t("fees.collect.title")}
          </Button>
        )}
        {collects && account.advance > 0 && account.dues.length > 0 && (
          <Button onPress={() => setAsking({ kind: "advance" })}>{t("fees.useAdvance")}</Button>
        )}
        {asks && account.dues.length > 0 && (
          <Button onPress={() => ask({ kind: "concession" })}>{t("fees.ask.concession")}</Button>
        )}
        {asks && account.advance > 0 && <Button onPress={() => ask({ kind: "refund" })}>{t("fees.ask.refund")}</Button>}
        {account.can.includes("charge") && (
          <Button onPress={() => setAsking({ kind: "charge" })}>{t("fees.singleCharge")}</Button>
        )}
        {account.can.includes("charge") && account.optional_fees.length > 0 && (
          <Button onPress={() => setAsking({ kind: "optional" })}>{t("fees.optional")}</Button>
        )}
      </div>
      <Section title={t("fees.dues")}>
        {!account.dues.length && <EmptyState>{t("fees.nothingDue")}</EmptyState>}
        <ul className="plain">
          {account.dues.map((d) => (
            <li key={d.charge_id}>
              <span>
                {[d.fee_head, d.instalment].filter(Boolean).join(", ")} {d.overdue && <Status value="overdue" />}
                <span className="hint">
                  {t("fees.dueOn", { date: dates.date(d.due_on) })}
                  {d.year_name && `, ${d.year_name}`}
                  {d.concession > 0 && `, ${t("fees.concessionOf", { amount: money(d.concession) })}`}
                  {d.paid > 0 && `, ${t("fees.paidOf", { amount: money(d.paid) })}`}
                </span>
              </span>
              <strong>{money(d.left)}</strong>
            </li>
          ))}
        </ul>
      </Section>
      <Section title={t("fees.entries")}>
        {!account.entries.length && <EmptyState>{t("fees.noEntries")}</EmptyState>}
        <ul className="plain">
          {account.entries.map((e) => (
            <li key={e.id} className={e.reversed ? "undone" : undefined}>
              <span>
                {t(`fees.kinds.${e.kind}`)}
                {e.fee_head && `: ${[e.fee_head, e.instalment].filter(Boolean).join(", ")}`}{" "}
                {e.reversed && <Status value="cancelled" />}
                {e.cleared !== null && !e.reversed && <Status value={e.cleared ? "cleared" : "notCleared"} />}
                <span className="hint">
                  {[dates.date(e.on), e.method && t(`fees.methods.${e.method}`), e.reference, e.reason, e.by].filter(Boolean).join(", ")}
                </span>
                {e.receipt_id && e.kind === "payment" && (
                  <Link to={`/fees/receipts/${e.receipt_id}`}>{t("fees.receiptNumber", { number: e.receipt_number })}</Link>
                )}
              </span>
              <span className="amounts">
                <strong>{money(e.amount)}</strong>
                <span className="hint">{t("fees.balanceAfter", { amount: money(e.balance) })}</span>
                {!e.reversed && (
                  <span className="actions">
                    {collects && e.cleared === false && (
                      <Button kind="quiet" onPress={() => setAsking({ kind: "cheque", entry: e })}>
                        {t("fees.cheque.title")}
                      </Button>
                    )}
                    {asks && e.kind === "payment" && e.method === "online" && account.advance > 0 && (
                      <Button
                        kind="quiet"
                        aria-label={t("fees.ask.returnNamed", { amount: money(Math.abs(e.amount)) })}
                        onPress={() => ask({ kind: "refund", entry: e })}
                      >
                        {t("fees.ask.refund")}
                      </Button>
                    )}
                    {asks && e.method !== "online" && ["payment", "charge", "late_fee", "concession"].includes(e.kind) && (
                      <Button
                        kind="quiet"
                        aria-label={t("fees.ask.reverseNamed", { what: t(`fees.kinds.${e.kind}`), amount: money(Math.abs(e.amount)) })}
                        onPress={() => ask({ kind: "reversal", entry: e })}
                      >
                        {t("fees.ask.reverse")}
                      </Button>
                    )}
                  </span>
                )}
              </span>
            </li>
          ))}
        </ul>
      </Section>
      <Calls studentId={account.student_id} adds={collects} onAdd={() => setAsking({ kind: "call" })} />
      {asking?.kind === "collect" && <CollectForm account={account} onClose={close} />}
      {asking?.kind === "advance" && <UseAdvance account={account} onClose={close} />}
      {asking?.kind === "ask" && <AskForm account={account} asked={asking.asked} onClose={close} />}
      {asking?.kind === "cheque" && <Cheque entry={asking.entry} schoolId={account.school_id} onClose={close} />}
      {asking?.kind === "charge" && <SingleCharge account={account} onClose={close} />}
      {asking?.kind === "optional" && <Optional account={account} onClose={close} />}
      {asking?.kind === "call" && <Call studentId={account.student_id} onClose={close} />}
    </Page>
  );
}

function Buttons({ action, pending, onClose }: { action: string; pending: boolean; onClose: () => void }) {
  const { t } = useTranslation();
  return (
    <div className="actions">
      <Button type="submit" kind="primary" isPending={pending}>
        {action}
      </Button>
      <Button onPress={onClose}>{t("common.cancel")}</Button>
    </div>
  );
}

function UseAdvance({ account, onClose }: { account: FeeAccount; onClose: () => void }) {
  const { t } = useTranslation();
  const money = useMoney();
  const once = useOnce();
  const amount = Math.min(account.advance, account.dues.reduce((sum, d) => sum + d.left, 0));
  const save = useAction(
    () =>
      send(
        api.POST("/students/{student_id}/fee-advance", {
          params: { path: { student_id: account.student_id }, ...once },
          body: { amount },
        }),
      ),
    { refresh: [FEES], success: t("fees.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t("fees.useAdvance")} onClose={onClose}>
      <Form error={save.error} onSubmit={() => void save.run()}>
        <p>{t("fees.useAdvanceText", { amount: money(amount) })}</p>
        <Buttons action={t("fees.useAdvance")} pending={save.pending} onClose={onClose} />
      </Form>
    </Dialog>
  );
}

function Cheque({ entry, schoolId, onClose }: { entry: FeeEntry; schoolId: string; onClose: () => void }) {
  const { t } = useTranslation();
  const money = useMoney();
  const fine = useFeeSettings(schoolId).data?.cheque_return_charge;
  const [result, setResult] = useState<"cleared" | "returned">("cleared");
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/fee-entries/{entry_id}/cheque", {
          params: { path: { entry_id: entry.id } },
          body: { result, on: v.on ?? "", charge_return: v.fine === "on", note: v.note?.trim() || null },
        }),
      ),
    { refresh: [FEES], success: t("fees.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t("fees.cheque.title")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <p>{t("fees.cheque.text", { amount: money(-entry.amount), reference: entry.reference })}</p>
        <SelectField
          label={t("fees.cheque.result")}
          value={result}
          onChange={(e) => setResult(e.target.value as "cleared")}
          options={(["cleared", "returned"] as const).map((r) => ({ value: r, label: t(`fees.cheque.${r}`) }))}
        />
        <TextField name="on" type="date" label={t("fees.cheque.on")} defaultValue={today()} isRequired />
        {result === "returned" && (
          <>
            <Notice>{t("fees.cheque.returnedText")}</Notice>
            {fine && <CheckField name="fine" label={t("fees.cheque.fine", { amount: money(fine) })} defaultSelected />}
          </>
        )}
        <TextField name="note" label={t("students.note")} minLength={3} maxLength={500} />
        <Buttons action={t("fees.cheque.save")} pending={save.pending} onClose={onClose} />
      </Form>
    </Dialog>
  );
}

function SingleCharge({ account, onClose }: { account: FeeAccount; onClose: () => void }) {
  const { t } = useTranslation();
  const once = useOnce();
  const heads = (useFeeHeads(account.school_id).data ?? []).filter((h) => h.status === "active");
  const years = (useYears(account.school_id).data ?? []).filter((y) => y.status !== "closed");
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/students/{student_id}/fee-charges", {
          params: { path: { student_id: account.student_id }, ...once },
          body: {
            fee_head_id: v.fee_head_id ?? "",
            year_id: v.year_id ?? "",
            amount: toPaise(v.amount) ?? 0,
            due_on: v.due_on ?? "",
            reason: v.reason ?? "",
          },
        }),
      ),
    { refresh: [FEES], success: t("fees.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t("fees.singleCharge")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <p>{t("fees.singleText")}</p>
        <SelectField name="fee_head_id" label={t("fees.head")} options={heads.map((h) => ({ value: h.id, label: h.name }))} />
        <SelectField
          name="year_id"
          label={t("academics.year")}
          key={years.length}
          defaultValue={years.find((y) => y.status === "current")?.id}
          options={years.map((y) => ({ value: y.id, label: y.name }))}
        />
        <MoneyField name="amount" label={t("fees.amount")} hint={t("fees.amountHint")} isRequired />
        <TextField name="due_on" type="date" label={t("fees.dueDate")} defaultValue={today()} isRequired />
        <TextField name="reason" label={t("common.reason")} isRequired minLength={3} maxLength={500} />
        <Buttons action={t("fees.singleCharge")} pending={save.pending} onClose={onClose} />
      </Form>
    </Dialog>
  );
}

function Optional({ account, onClose }: { account: FeeAccount; onClose: () => void }) {
  const { t } = useTranslation();
  const [chosen, setChosen] = useState<readonly string[]>(account.optional_fees.filter((f) => f.chosen).map((f) => f.fee_head_id));
  const save = useAction(
    () =>
      send(
        api.PUT("/students/{student_id}/optional-fees", {
          params: { path: { student_id: account.student_id } },
          body: { year_id: account.year_id ?? "", fee_head_ids: [...chosen] },
        }),
      ),
    { refresh: [FEES], success: t("fees.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t("fees.optional")} onClose={onClose}>
      <Form error={save.error} onSubmit={() => void save.run()}>
        <p>{t("fees.optionalText")}</p>
        <FieldGroup legend={t("fees.optional")} errorName="fee_head_ids">
          {account.optional_fees.map((f) => (
            <CheckField
              key={f.fee_head_id}
              label={f.name}
              isSelected={chosen.includes(f.fee_head_id)}
              onChange={(on) => setChosen(on ? [...chosen, f.fee_head_id] : chosen.filter((x) => x !== f.fee_head_id))}
            />
          ))}
        </FieldGroup>
        <Buttons action={t("fees.saveOptional")} pending={save.pending} onClose={onClose} />
      </Form>
    </Dialog>
  );
}

function Calls({ studentId, adds, onAdd }: { studentId: string; adds: boolean; onAdd: () => void }) {
  const { t } = useTranslation();
  const dates = useDates();
  const query = useFees(["calls", studentId], () =>
    send(api.GET("/students/{student_id}/fee-follow-ups", { params: { path: { student_id: studentId } } })),
  );
  return (
    <Section title={t("fees.calls.title")}>
      <ul className="plain">
        {query.data?.map((c) => (
          <li key={c.id}>
            <span>
              <Status value={c.result} /> {c.note}
              {c.promised_on && <span className="hint">{t("fees.calls.promised", { date: dates.date(c.promised_on) })}</span>}
            </span>
            <span className="hint">
              {c.by}, {dates.long(c.at)}
            </span>
          </li>
        ))}
      </ul>
      {adds && (
        <div>
          <Button onPress={onAdd}>{t("fees.calls.add")}</Button>
        </div>
      )}
    </Section>
  );
}

export function Call({ studentId, onClose }: { studentId: string; onClose: () => void }) {
  const { t } = useTranslation();
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/students/{student_id}/fee-follow-ups", {
          params: { path: { student_id: studentId } },
          body: { result: v.result as "reached", note: v.note?.trim() || null, promised_on: v.promised_on || null },
        }),
      ),
    { refresh: [FEES], success: t("fees.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t("fees.calls.add")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <SelectField
          name="result"
          label={t("attendance.callResult")}
          options={(["reached", "not_reached", "wrong_number"] as const).map((r) => ({ value: r, label: t(`status.${r}`) }))}
        />
        <TextField name="promised_on" type="date" label={t("fees.calls.promisedOn")} />
        <TextField name="note" label={t("students.note")} minLength={3} maxLength={500} />
        <Buttons action={t("attendance.saveCall")} pending={save.pending} onClose={onClose} />
      </Form>
    </Dialog>
  );
}
