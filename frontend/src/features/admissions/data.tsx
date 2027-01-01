import { useQuery } from "@tanstack/react-query";

import { api, send } from "../../api/client";

/** Every admission query starts with this key, so any change refreshes all of them together. */
export const ADMISSIONS = "admissions";

export function useAdmissionData<T>(key: unknown[], load: () => Promise<T>, enabled = true) {
  return useQuery({ queryKey: [ADMISSIONS, ...key], queryFn: load, enabled });
}

const path = (school_id: string | undefined) => ({ params: { path: { school_id: school_id ?? "" } } });

export const useSettings = (school_id: string | undefined) =>
  useAdmissionData(
    ["settings", school_id],
    () => send(api.GET("/admissions/schools/{school_id}/settings", path(school_id))),
    school_id !== undefined,
  );

export const useNotice = (school_id: string) =>
  useAdmissionData(["notice", school_id], () => send(api.GET("/admissions/schools/{school_id}/notice", path(school_id))));

export const useRounds = (school_id: string) =>
  useAdmissionData(["rounds", school_id], () => send(api.GET("/admissions/schools/{school_id}/rounds", path(school_id))));

export const DOCUMENTS = [
  "birth_certificate",
  "previous_report",
  "transfer_certificate",
  "photograph",
  "address_proof",
  "category_certificate",
  "other",
] as const;
