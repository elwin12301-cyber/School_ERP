import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { api, type MarkStatus, send } from "../../api/client";
import { useAcademic } from "../academics/data";

/** Every attendance query starts with this key, so any change refreshes all of them together. */
export const ATTENDANCE = "attendance";
export const STATUSES = ["present", "absent", "late", "half_day", "leave"] as const satisfies readonly MarkStatus[];
export const KINDS = ["illness", "family", "travel", "religious", "other"] as const;
export type Kind = (typeof KINDS)[number];

export function useAttendance<T>(key: unknown[], load: () => Promise<T>, enabled = true) {
  return useQuery({ queryKey: [ATTENDANCE, ...key], queryFn: load, enabled });
}

export const useOwnRegisters = (enabled: boolean) =>
  useAttendance(["mine"], () => send(api.GET("/me/attendance")), enabled);

export const useAttendanceSettings = (school_id: string) =>
  useAttendance(["settings", school_id], () =>
    send(api.GET("/schools/{school_id}/attendance-settings", { params: { path: { school_id } } })),
  );

export const useSchoolDays = (year_id: string) =>
  useAttendance(["days", year_id], () =>
    send(api.GET("/academic-years/{year_id}/school-days", { params: { path: { year_id } } })),
  );

export const useSectionOf = (section_id: string) =>
  useAcademic(["section", section_id], () =>
    send(api.GET("/sections/{section_id}", { params: { path: { section_id } } })),
  );

/** "3.5 of 5 days (70%)", or that nothing counts yet. */
export function useShare() {
  const { t, i18n } = useTranslation();
  const number = new Intl.NumberFormat(i18n.language, { maximumFractionDigits: 1 });
  return (item: { attended: number; held: number; percentage: number | null }) =>
    item.percentage === null
      ? t("attendance.noDays")
      : t("attendance.share", {
          attended: number.format(item.attended),
          held: item.held,
          percentage: number.format(item.percentage),
        });
}

/** A day some days before or after another, as the API writes it. */
export function shift(on: string, days: number) {
  const date = new Date(`${on}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}
