import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { today } from "../../app/dates";
import { Button, Details, EmptyState, Form, LinkButton, Loading, Notice, Page, Section, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { FEES, MoneyField, toPaise, useFees, useMoney } from "./data";

export function MyDay() {
  const { t } = useTranslation();
  const found = useStudentSchools("fee.collect");
  const [on, setOn] = useState(today());
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page title={t("fees.day.title")} actions={<LinkButton to="/fees">{t("fees.back")}</LinkButton>}>
      <div className="filters">
        <SchoolChoice found={found} />
        <TextField type="date" label={t("attendance.date")} value={on} isRequired onChange={(day) => day && setOn(day)} />
      </div>
      <Day key={`${found.school.id} ${on}`} schoolId={found.school.id} on={on} />
    </Page>
  );
}

function Day({ schoolId, on }: { schoolId: string; on: string }) {
  const { t } = useTranslation();
  const money = useMoney();
  const [counted, setCounted] = useState("");
  const path = { school_id: schoolId };
  const query = useFees(["day", schoolId, on], () => send(api.GET("/schools/{school_id}/my-fee-day", { params: { path, query: { on } } })));
  const close = useAction(
    (expected_cash: number, note: string) =>
      send(
        api.POST("/schools/{school_id}/my-fee-day/close", {
          params: { path },
          body: { on, expected_cash, counted_cash: counted.trim() === "0" ? 0 : (toPaise(counted) ?? 0), note: note.trim() || null },
        }),
      ),
    { refresh: [FEES], success: t("fees.day.closed") },
  );
  return (
    <Loaded query={query}>
      {(day) => {
        const typed = counted.trim() === "0" ? 0 : toPaise(counted);
        const difference = typed === null ? 0 : typed - day.expected_cash;
        return (
          <>
            <Section title={t("fees.day.collected")}>
              {!day.totals.length && <EmptyState>{t("fees.day.nothing")}</EmptyState>}
              <Details
                items={[
                  ...day.totals.map((m): [string, string] => [
                    t(`fees.methods.${m.method}`),
                    t("fees.day.receipts", { count: m.receipts, amount: money(m.amount) }),
                  ]),
                  ...(day.refunds ? [[t("fees.day.refunds"), money(day.refunds)] as [string, string]] : []),
                  ...(day.cancelled ? [[t("fees.day.cancelled"), String(day.cancelled)] as [string, string]] : []),
                  [t("fees.day.expected"), <strong>{money(day.expected_cash)}</strong>],
                ]}
              />
            </Section>
            {day.closed ? (
              <Notice kind={day.difference ? "error" : "success"}>
                <p>{t("fees.day.closedWith", { amount: money(day.counted_cash ?? 0) })}</p>
                {!!day.difference && <p>{t("fees.day.difference", { amount: money(day.difference) })}</p>}
                {day.note && <p>{day.note}</p>}
              </Notice>
            ) : (
              <Section title={t("fees.day.close")}>
                <Form error={close.error} onSubmit={(v) => void close.run(day.expected_cash, v.note ?? "")}>
                  <p>{t("fees.day.closeText")}</p>
                  <MoneyField
                    label={t("fees.day.counted")}
                    value={counted}
                    onChange={setCounted}
                    validate={(v) => (v.trim() !== "0" && !toPaise(v) ? t("fees.amountHint") : null)}
                    isRequired
                  />
                  {difference !== 0 && (
                    <>
                      <Notice>{t("fees.day.difference", { amount: money(difference) })}</Notice>
                      <TextField name="note" label={t("fees.day.note")} isRequired minLength={3} maxLength={500} />
                    </>
                  )}
                  <div className="actions">
                    <Button type="submit" kind="primary" isPending={close.pending}>
                      {t("fees.day.close")}
                    </Button>
                  </div>
                </Form>
              </Section>
            )}
          </>
        );
      }}
    </Loaded>
  );
}
