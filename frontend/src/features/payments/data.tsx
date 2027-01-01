import { useQuery } from "@tanstack/react-query";

/** Every query about online payments starts with this key, so any change refreshes them together. */
export const PAYMENTS = "payments";

export function usePayments<T>(key: unknown[], load: () => Promise<T>, enabled = true) {
  return useQuery({ queryKey: [PAYMENTS, ...key], queryFn: load, enabled });
}
