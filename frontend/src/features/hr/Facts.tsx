import { useTranslation } from "react-i18next";

import type { StaffRecord } from "../../api/client";
import { useDates } from "../../app/dates";
import { Details } from "../../components";

export function Facts({ record }: { record: StaffRecord }) {
  const { t } = useTranslation();
  const dates = useDates();
  const emergency = [record.emergency_name, record.emergency_phone].filter(Boolean).join(", ");
  const items: [string, string | null][] = [
    [t("staffing.staff.number"), record.employee_number],
    [t("staffing.staff.designation"), record.designation],
    [t("staffing.staff.department"), record.department],
    [t("staffing.staff.employment_type"), t(`staffing.staff.employment.${record.employment_type}`)],
    [t("staffing.staff.joined_on"), dates.date(record.joined_on)],
    [t("staffing.staff.born_on"), dates.date(record.born_on)],
    [t("staffing.staff.gender"), t(`staffing.staff.genders.${record.gender}`)],
    [t("staffing.staff.phone"), record.phone],
    [t("staffing.staff.email"), record.email],
    [t("staffing.staff.address"), record.address],
    [t("staffing.staff.emergency"), emergency || null],
    [t("staffing.staff.qualifications"), record.qualifications],
    [t("staffing.staff.earlier_work"), record.earlier_work],
  ];
  return <Details items={items.filter(([, value]) => value)} />;
}
