import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send } from "../../api/client";
import { Details, Section, TextField } from "../../components";
import { useHrData } from "./data";

/** A staff member's own month. */
export function MyAttendance() {
  const { t } = useTranslation();
  const [month, setMonth] = useState(() => new Date().toLocaleDateString("en-CA").slice(0, 7));
  const found = useHrData(
    ["month", "mine", month],
    () => send(api.GET("/me/staff/months/{month}", { params: { path: { month } } })),
    month !== "",
  );
  const row = found.data?.items[0];
  return (
    <Section title={t("staffing.attendance.mine")}>
      <TextField type="month" label={t("staffing.attendance.month")} value={month} onChange={setMonth} isRequired />
      {row && (
        <Details
          items={(["present", "late", "half", "absent", "leave", "unpaid"] as const).map((name) => [
            t(`staffing.attendance.figures.${name}`),
            name === "leave" || name === "unpaid" ? row[name] / 100 : row[name],
          ])}
        />
      )}
    </Section>
  );
}
