import { useQuery } from "@tanstack/react-query";
import { type ComponentProps, useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type FeeMethod, send } from "../../api/client";
import { SelectField, TextField } from "../../components";

/** Every fee query starts with this key, so any change refreshes all of them together. */
export const FEES = "fees";
export const METHODS = ["cash", "cheque", "upi", "card_machine", "bank_transfer"] as const satisfies readonly FeeMethod[];

export function useFees<T>(key: unknown[], load: () => Promise<T>, enabled = true) {
  return useQuery({ queryKey: [FEES, ...key], queryFn: load, enabled });
}

/** Amounts are whole paise everywhere. Only here do they become ₹1,25,000.50. */
export function useMoney() {
  const { i18n } = useTranslation();
  const format = new Intl.NumberFormat(`${i18n.language}-IN`, { style: "currency", currency: "INR" });
  return (paise: number) => format.format(paise / 100);
}

/** "1,250.50" as paise. Null if it is not an amount. */
export function toPaise(text: string | undefined): number | null {
  const found = /^(\d{1,10})(?:\.(\d{1,2}))?$/.exec((text ?? "").replace(/[,\s₹]/g, ""));
  if (!found) return null;
  return Number(found[1]) * 100 + Number((found[2] ?? "").padEnd(2, "0"));
}

export const inRupees = (paise: number | null | undefined) =>
  paise === null || paise === undefined ? "" : paise % 100 ? (paise / 100).toFixed(2) : String(paise / 100);

type MoneyProps = Omit<ComponentProps<typeof TextField>, "type" | "inputMode" | "pattern">;

export function MoneyField(props: MoneyProps) {
  const { t } = useTranslation();
  return (
    <TextField
      {...props}
      inputMode="decimal"
      validate={(value) => (value && !toPaise(value) ? t("fees.amountHint") : null)}
      maxLength={16}
    />
  );
}

export function MethodField({ value, onChange }: { value: FeeMethod; onChange: (method: FeeMethod) => void }) {
  const { t } = useTranslation();
  return (
    <SelectField
      label={t("fees.method")}
      value={value}
      onChange={(e) => onChange(e.target.value as FeeMethod)}
      options={METHODS.map((m) => ({ value: m, label: t(`fees.methods.${m}`) }))}
    />
  );
}

/**
 * Made when a form opens and sent with every try. If an answer is lost, saving again finds the first
 * result instead of recording the money twice.
 */
export function useOnce() {
  const [key] = useState(() => crypto.randomUUID());
  return { header: { "Idempotency-Key": key } };
}

export const useFeeSettings = (school_id: string | undefined) =>
  useFees(
    ["settings", school_id],
    () => send(api.GET("/schools/{school_id}/fee-settings", { params: { path: { school_id: school_id ?? "" } } })),
    school_id !== undefined,
  );

export const useFeeHeads = (school_id: string | undefined) =>
  useFees(
    ["heads", school_id],
    () => send(api.GET("/schools/{school_id}/fee-heads", { params: { path: { school_id: school_id ?? "" } } })),
    school_id !== undefined,
  );

export const useConcessionKinds = (school_id: string | undefined) =>
  useFees(
    ["kinds", school_id],
    () => send(api.GET("/schools/{school_id}/concession-kinds", { params: { path: { school_id: school_id ?? "" } } })),
    school_id !== undefined,
  );

export const useFeePlan = (year_id: string | undefined) =>
  useFees(
    ["plan", year_id],
    () => send(api.GET("/academic-years/{year_id}/fee-plan", { params: { path: { year_id: year_id ?? "" } } })),
    year_id !== undefined,
  );

export const useAccount = (student_id: string) =>
  useFees(["account", student_id], () => send(api.GET("/students/{student_id}/fees", { params: { path: { student_id } } })));
