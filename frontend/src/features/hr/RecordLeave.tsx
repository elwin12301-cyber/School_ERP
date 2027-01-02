import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, Form, Section, SelectField, TextField } from "../../components";
import { Balances } from "./Balances";
import { HR, useHrData } from "./data";

/** Balances on a person's record, and changes to them with a reason. */
export function RecordLeave({ staffId }: { staffId: string }) {
  const { t } = useTranslation();
  const [round, setRound] = useState(0);
  const path = { params: { path: { staff_id: staffId } } };
  const balances = useHrData(["balances", staffId], () => send(api.GET("/hr/staff/{staff_id}/balances", path)));
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/hr/staff/{staff_id}/balances", {
          ...path,
          body: { type_id: v.type_id ?? "", days: Math.round(Number(v.days) * 100), reason: v.reason ?? "" },
        }),
      ),
    { refresh: [HR], success: t("staffing.leave.adjusted"), onDone: () => setRound((n) => n + 1) },
  );
  const items = balances.data?.items ?? [];
  return (
    <Section title={t("staffing.leave.balances")}>
      <Balances items={items} />
      {items.length > 0 && (
        <Form key={round} label={t("staffing.leave.adjust")} error={save.error} onSubmit={(v) => void save.run(v)}>
          <SelectField
            name="type_id"
            label={t("staffing.leave.type")}
            options={items.map((b) => ({ value: b.type_id, label: b.name }))}
          />
          <TextField name="days" type="number" label={t("staffing.leave.change")} hint={t("staffing.leave.changeHint")} isRequired />
          <TextField name="reason" label={t("common.reason")} isRequired minLength={3} maxLength={500} />
          <div className="actions">
            <Button type="submit" isPending={save.pending}>
              {t("staffing.leave.adjust")}
            </Button>
          </div>
        </Form>
      )}
    </Section>
  );
}
