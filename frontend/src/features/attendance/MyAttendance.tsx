import { useTranslation } from "react-i18next";

import { today } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { LinkButton, Section, Status } from "../../components";
import { useSectionName } from "../students/data";
import { useOwnRegisters } from "./data";

/** On the overview of a class teacher: one tap to today's register. */
export function MyAttendance() {
  const { t } = useTranslation();
  const { canAnywhere } = usePermissions();
  const name = useSectionName();
  const own = useOwnRegisters(canAnywhere("attendance.view"));
  if (!own.data?.length) return null;
  return (
    <Section title={t("attendance.today")}>
      <ul className="plain">
        {own.data.map((s) => (
          <li key={s.section_id}>
            <span>
              {name(s)} <Status value={s.day !== "school_day" ? s.day : s.marked ? "marked" : "notMarked"} />
            </span>
            <LinkButton
              to={`/attendance/sections/${s.section_id}/${today()}`}
              kind={s.marked || s.day !== "school_day" ? "secondary" : "primary"}
            >
              {t(s.marked || s.day !== "school_day" ? "attendance.open" : "attendance.mark")}
            </LinkButton>
          </li>
        ))}
      </ul>
    </Section>
  );
}
