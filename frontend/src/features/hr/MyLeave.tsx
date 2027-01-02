import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type StaffLeave, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, CheckField, Form, Notice, Section, SelectField, Table, TextField, usePages } from "../../components";
import { Balances } from "./Balances";
import { HR, useHrData } from "./data";

/** A staff member's balances and requests, made for a phone (Story 2). */
export function MyLeave() {
  const { t } = useTranslation();
  const dates = useDates();
  const balances = useHrData(["balances", "mine"], () => send(api.GET("/me/staff/balances")));
  const pages = usePages<StaffLeave>([HR, "leave", "mine"], (cursor) =>
    send(api.GET("/me/staff/leave", { params: { query: { cursor } } })),
  );
  const withdraw = useAction(
    (row: StaffLeave) =>
      send(
        api.POST("/me/staff/leave/{leave_id}/withdraw", {
          params: { path: { leave_id: row.id } },
          body: { version: row.version },
        }),
      ),
    { refresh: [HR], success: t("staffing.leave.withdrawn") },
  );
  const today = new Date().toLocaleDateString("en-CA");
  return (
    <Section title={t("staffing.leave.mine")}>
      <Balances items={balances.data?.items ?? []} />
      {(balances.data?.items.length ?? 0) > 0 && <Ask types={balances.data?.items ?? []} />}
      {withdraw.error && <Notice kind="error">{withdraw.error.message}</Notice>}
      <Table
        label={t("staffing.leave.mine")}
        pages={pages}
        rowKey={(r) => r.id}
        empty={t("staffing.leave.noneMine")}
        columns={[
          { title: t("staffing.leave.days"), cell: (r) => dates.range(r.first_day, r.last_day) },
          { title: t("staffing.leave.type"), cell: (r) => `${r.type_name}, ${r.days / 100}` },
          {
            title: t("staffing.leave.status"),
            cell: (r) => [t(`staffing.leave.states.${r.status}`), r.note].filter(Boolean).join(": "),
          },
          {
            title: t("staffing.leave.action"),
            cell: (r) =>
              r.status === "waiting" || (r.status === "approved" && r.first_day > today) ? (
                <Button
                  aria-label={t("staffing.leave.withdrawOf", { date: dates.date(r.first_day) })}
                  onPress={() => void withdraw.run(r)}
                >
                  {t("staffing.leave.withdraw")}
                </Button>
              ) : null,
          },
        ]}
      />
    </Section>
  );
}

function Ask({ types }: { types: { type_id: string; name: string }[] }) {
  const { t } = useTranslation();
  const [type, setType] = useState(types[0]?.type_id ?? "");
  const [first, setFirst] = useState("");
  const [last, setLast] = useState("");
  const [half, setHalf] = useState(false);
  const until = half ? first : last || first;
  const body = { type_id: type, first_day: first, last_day: until, half };
  const count = useHrData(
    ["count", body],
    () => send(api.POST("/me/staff/leave/count", { body })),
    first !== "" && until >= first,
  );
  const save = useAction(
    (reason: string) => send(api.POST("/me/staff/leave", { body: { ...body, ...(reason && { reason }) } })),
    {
      refresh: [HR],
      success: t("staffing.leave.sent"),
      onDone: () => {
        setFirst("");
        setLast("");
        setHalf(false);
      },
    },
  );
  return (
    <Form label={t("staffing.leave.ask")} error={save.error} onSubmit={({ reason = "" }) => void save.run(reason)}>
      <SelectField
        name="type_id"
        label={t("staffing.leave.type")}
        value={type}
        onChange={(e) => setType(e.target.value)}
        options={types.map((k) => ({ value: k.type_id, label: k.name }))}
      />
      <TextField name="first_day" type="date" label={t("staffing.leave.first")} value={first} onChange={setFirst} isRequired />
      {!half && <TextField name="last_day" type="date" label={t("staffing.leave.last")} value={last} onChange={setLast} />}
      <CheckField label={t("staffing.leave.half")} isSelected={half} onChange={setHalf} />
      {count.data && (
        <Notice>
          <p>{t("staffing.leave.counted", { days: count.data.days / 100, remaining: count.data.remaining / 100 })}</p>
          {count.data.unpaid_days > 0 && <p>{t("staffing.leave.unpaid", { days: count.data.unpaid_days / 100 })}</p>}
        </Notice>
      )}
      <TextField name="reason" label={t("common.reason")} maxLength={500} />
      <div className="actions">
        <Button type="submit" kind="primary" isPending={save.pending}>
          {t("staffing.leave.ask")}
        </Button>
      </div>
    </Form>
  );
}
