import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, Form, Loading, Page, Section, TextField } from "../../components";
import { NotFound } from "../errors/NotFound";
import { HR, useMyStaffRecord } from "./data";
import { Documents } from "./Documents";
import { Facts } from "./Facts";
import { MyAttendance } from "./MyAttendance";
import { MyLeave } from "./MyLeave";
import { MySlips } from "./MySlips";

/** A staff member's own record, and the corrections they asked for. */
export function MyRecord() {
  const { t } = useTranslation();
  const dates = useDates();
  const mine = useMyStaffRecord();
  const [round, setRound] = useState(0);
  const ask = useAction((text: string) => send(api.POST("/me/staff/corrections", { body: { text } })), {
    refresh: [HR],
    success: t("staffing.corrections.sent"),
    onDone: () => setRound((n) => n + 1),
  });
  if (mine.isPending) return <Loading />;
  if (!mine.data) return <NotFound />;
  const state = (accepted: boolean | null) =>
    t(`staffing.corrections.${accepted === null ? "open" : accepted ? "accepted" : "refused"}`);
  return (
    <Page title={t("staffing.mine.title")}>
      <Facts record={mine.data.staff} />
      <MyLeave />
      <MyAttendance />
      <MySlips />
      <Documents />
      <Section title={t("staffing.corrections.title")}>
        {mine.data.corrections.length > 0 && (
          <ul className="plain">
            {mine.data.corrections.map((c) => (
              <li key={c.id}>
                {c.text}
                <span className="hint">
                  {" "}
                  {[dates.date(c.asked_at.slice(0, 10)), state(c.accepted), c.note].filter(Boolean).join(", ")}
                </span>
              </li>
            ))}
          </ul>
        )}
        <Form key={round} error={ask.error} onSubmit={({ text = "" }) => void ask.run(text)}>
          <TextField name="text" label={t("staffing.corrections.ask")} hint={t("staffing.corrections.askHint")} isRequired minLength={3} maxLength={1000} />
          <div className="actions">
            <Button type="submit" isPending={ask.pending}>
              {t("staffing.corrections.send")}
            </Button>
          </div>
        </Form>
      </Section>
    </Page>
  );
}
