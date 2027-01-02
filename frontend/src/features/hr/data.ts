import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { api, send } from "../../api/client";

/** Every staff query starts with this key, so any change refreshes all of them together. */
export const HR = "hr";

export const GENDERS = ["female", "male", "other", "not_stated"] as const;
export const EMPLOYMENT = ["permanent", "probation", "contract", "part_time"] as const;
export const DOCUMENT_KINDS = [
  "appointment_letter",
  "identity_proof",
  "address_proof",
  "qualification",
  "experience",
  "police_check",
  "photograph",
  "other",
] as const;
export const WEEK = [1, 2, 3, 4, 5, 6, 7] as const;

export function useHrData<T>(key: unknown[], load: () => Promise<T>, enabled = true) {
  return useQuery({ queryKey: [HR, ...key], queryFn: load, enabled });
}

/** Fails with "not found" for people who have no staff record. */
export const useMyStaffRecord = (enabled = true) =>
  useQuery({
    queryKey: [HR, "mine"],
    queryFn: () => send(api.GET("/me/staff")),
    enabled,
    retry: false,
  });

/** What was typed, without the fields left empty. */
export const filled = (values: Record<string, string>) =>
  Object.fromEntries(Object.entries(values).filter(([, v]) => v !== ""));

/** "2027-04" as April 2027. */
export function useMonthName() {
  const { i18n } = useTranslation();
  const format = new Intl.DateTimeFormat(`${i18n.language}-IN`, { month: "long", year: "numeric", timeZone: "UTC" });
  return (month: string) => format.format(new Date(`${month}-01`));
}
