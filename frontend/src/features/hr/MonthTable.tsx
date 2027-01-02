import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type StaffMonth, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, Dialog, Form, SelectField, TextField } from "../../components";
import { HR } from "./data";

const FIGURES = ["present", "late", "half", "absent", "leave", "unpaid", "missing"] as const;

/** The counts of a month. Leave and unpaid days arrive in hundredths. */
export function MonthTable({ month, asks }: { month: StaffMonth; asks?: boolean }) {
  const { t } = useTranslation();
  const [person, setPerson] = useState<{ id: string; name: string } | null>(null);
  const shown = (row: StaffMonth["items"][number], name: (typeof FIGURES)[number]) =>
    name === "leave" || name === "unpaid" ? row[name] / 100 : row[name];
  return (
    <>
      <div className="wide-table" tabIndex={0} role="region" aria-label={t("staffing.attendance.month")}>
        <table>
          <thead>
            <tr>
              <th scope="col">{t("staffing.staff.name")}</th>
              {FIGURES.map((name) => (
                <th key={name} scope="col">
                  {t(`staffing.attendance.figures.${name}`)}
                </th>
              ))}
              {asks && <th scope="col">{t("staffing.leave.action")}</th>}
            </tr>
          </thead>
          <tbody>
            {month.items.map((row) => (
              <tr key={row.staff_id}>
                <th scope="row">{row.full_name}</th>
                {FIGURES.map((name) => (
                  <td key={name}>{shown(row, name)}</td>
                ))}
                {asks && (
                  <td>
                    <Button
                      aria-label={t("staffing.attendance.askOf", { name: row.full_name })}
                      onPress={() => setPerson({ id: row.staff_id, name: row.full_name })}
                    >
                      {t("staffing.attendance.ask")}
                    </Button>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {person && <Ask person={person} month={month.month} onClose={() => setPerson(null)} />}
    </>
  );
}

function Ask({ person, month, onClose }: { person: { id: string; name: string }; month: string; onClose: () => void }) {
  const { t } = useTranslation();
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/hr/staff/{staff_id}/day-changes", {
          params: { path: { staff_id: person.id } },
          body: { on: v.on ?? "", status: v.status as "present", reason: v.reason ?? "" },
        }),
      ),
    { refresh: [HR], success: t("staffing.leave.sent"), onDone: onClose },
  );
  return (
    <Dialog title={person.name} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <TextField name="on" type="date" label={t("staffing.leave.on")} defaultValue={`${month}-01`} isRequired />
        <SelectField
          name="status"
          label={t("staffing.attendance.shouldBe")}
          options={["present", "absent", "half", "late"].map((s) => ({ value: s, label: t(`staffing.attendance.states.${s}`) }))}
        />
        <TextField name="reason" label={t("common.reason")} isRequired minLength={3} maxLength={500} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("staffing.attendance.ask")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
