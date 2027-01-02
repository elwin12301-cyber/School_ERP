import { useQuery } from "@tanstack/react-query";
import { useId } from "react";

/** Every query of communication starts with this key, so any change refreshes them together. */
export const COMM = "communication";

export function useCommData<T>(key: unknown[], load: () => Promise<T>, enabled = true) {
  return useQuery({ queryKey: [COMM, ...key], queryFn: load, enabled, retry: false });
}

type AreaProps = { label: string; value: string; onChange: (text: string) => void; max: number; rows?: number };

export function TextArea({ label, value, onChange, max, rows = 5 }: AreaProps) {
  const id = useId();
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <textarea id={id} rows={rows} value={value} onChange={(e) => onChange(e.target.value)} required maxLength={max} />
    </div>
  );
}
