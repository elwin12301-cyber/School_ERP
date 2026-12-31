import { type ReactNode, useId, useState } from "react";
import { useTranslation } from "react-i18next";

import type { ApiError } from "../../api/client";
import { Button } from "../../components";

type Props = {
  label: string;
  hint?: string;
  accept: string;
  action: string;
  pending: boolean;
  error: ApiError | null;
  onUpload: (file: File) => void;
  children?: ReactNode;
};

/** Chooses one file and sends it. The browser's own file button works with every device. */
export function FileField({ label, hint, accept, action, pending, error, onUpload, children }: Props) {
  const { t, i18n } = useTranslation();
  const id = useId();
  const [file, setFile] = useState<File | null>(null);
  const reason = error?.fields.file ?? error?.fields.name;
  const text = !error
    ? ""
    : reason && i18n.exists(`students.fileReasons.${reason}`)
      ? t(`students.fileReasons.${reason}`)
      : error.message;
  return (
    <form
      className="form"
      onSubmit={(event) => {
        event.preventDefault();
        if (file) onUpload(file);
      }}
    >
      <div className="form-body">
        {children}
        <div className="field">
          <label htmlFor={id}>{label}</label>
          {hint && (
            <span className="hint" id={`${id}-hint`}>
              {hint}
            </span>
          )}
          <input
            id={id}
            type="file"
            accept={accept}
            required
            aria-invalid={text ? true : undefined}
            aria-describedby={`${hint ? `${id}-hint` : ""} ${id}-error`.trim()}
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />
          <span className="field-error" id={`${id}-error`} role="alert">
            {text}
          </span>
        </div>
        <div className="actions">
          <Button type="submit" isPending={pending}>
            {action}
          </Button>
        </div>
      </div>
    </form>
  );
}
