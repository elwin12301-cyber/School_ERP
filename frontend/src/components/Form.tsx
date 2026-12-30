import { type ReactNode, type SelectHTMLAttributes, use, useId, useState } from "react";
import {
  Button as AriaButton,
  Checkbox,
  FieldError,
  Form as AriaForm,
  FormValidationContext,
  Input,
  Label,
  Text,
  TextField as AriaTextField,
  type TextFieldProps,
} from "react-aria-components";
import { useTranslation } from "react-i18next";

import type { ApiError } from "../api/client";
import { useErrorText } from "../app/actions";
import { Notice } from "./Page";

export type Errors = Record<string, string>;

type FormProps = {
  onSubmit: (values: Record<string, string>) => void;
  error?: ApiError | null;
  children: ReactNode;
  label?: string;
};

/** Shows the server's reasons beside the fields, and one notice for the form as a whole. */
export function Form({ onSubmit, error: latest, children, label }: FormProps) {
  const { t, i18n } = useTranslation();
  const errorText = useErrorText();
  // Cleared at the first keystroke. If it waited until the field lost focus, the text would vanish
  // while the button below was being pressed, move the button, and lose the click.
  const [dismissed, setDismissed] = useState<ApiError | null>(null);
  const error = latest === dismissed ? null : latest;
  const errors: Errors = {};
  // `item` names what the problem is about, such as the overlapping year. It is not a field.
  const { item, ...reasons } = error?.fields ?? {};
  for (const [field, reason] of Object.entries(reasons)) {
    errors[field] = i18n.exists(`fieldErrors.${reason}`)
      ? t(`fieldErrors.${reason}`)
      : t("fieldErrors.other");
  }
  return (
    <AriaForm
      className="form"
      aria-label={label}
      validationErrors={errors}
      onSubmit={(event) => {
        event.preventDefault();
        // React Aria dialogs are portals: their submit events must not reach a form around them.
        event.stopPropagation();
        const data = new FormData(event.currentTarget);
        onSubmit(Object.fromEntries([...data].map(([k, v]) => [k, typeof v === "string" ? v : ""])));
      }}
    >
      <div className="form-body" onInput={() => setDismissed(latest ?? null)}>
        {error && (
          <Notice kind="error">
            <p>{errorText(error)}</p>
            {item && <p>{t("common.about", { item })}</p>}
          </Notice>
        )}
        {children}
      </div>
    </AriaForm>
  );
}

type FieldProps = TextFieldProps & {
  label: string;
  hint?: string;
  suffix?: string;
  autoCapitalize?: string;
};

export function TextField({ label, hint, suffix, type, autoCapitalize, ...props }: FieldProps) {
  const { t } = useTranslation();
  const [shown, setShown] = useState(false);
  return (
    <AriaTextField {...props} type={type === "password" && shown ? "text" : type} className="field">
      <Label>
        {label}
        {!props.isRequired && !props.isReadOnly && type !== "search" && (
          <span className="optional"> {t("common.optional")}</span>
        )}
      </Label>
      {hint && (
        <Text slot="description" className="hint">
          {hint}
        </Text>
      )}
      <div className="control">
        <Input autoCapitalize={autoCapitalize} dir={type === "email" || type === "password" ? "ltr" : undefined} />
        {suffix && <span className="suffix">{suffix}</span>}
        {type === "password" && (
          <AriaButton className="button quiet" onPress={() => setShown(!shown)} aria-pressed={shown}>
            {shown ? t("common.hide") : t("common.show")}
          </AriaButton>
        )}
      </div>
      <FieldError className="field-error" />
    </AriaTextField>
  );
}

type SelectProps = SelectHTMLAttributes<HTMLSelectElement> & {
  label: string;
  hint?: string;
  errorName?: string;
  options: { value: string; label: string }[];
};

/** The browser's own list: it works with every keyboard, phone and screen reader. */
export function SelectField({ label, hint, options, errorName, ...props }: SelectProps) {
  const id = useId();
  const errors = use(FormValidationContext) as Errors | null;
  const problem = errors?.[errorName ?? props.name ?? ""];
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {hint && (
        <span className="hint" id={`${id}-hint`}>
          {hint}
        </span>
      )}
      <select
        {...props}
        id={id}
        aria-invalid={problem ? true : undefined}
        aria-describedby={`${hint ? `${id}-hint` : ""} ${problem ? `${id}-error` : ""}`.trim() || undefined}
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
      {problem && (
        <span className="field-error" id={`${id}-error`}>
          {problem}
        </span>
      )}
    </div>
  );
}

type GroupProps = { legend: string; errorName: string; optional?: boolean; columns?: boolean; children: ReactNode };

/** Several fields that answer one question, with the server's reason for all of them together. */
export function FieldGroup({ legend, errorName, optional, columns = true, children }: GroupProps) {
  const { t } = useTranslation();
  const id = useId();
  const problem = (use(FormValidationContext) as Errors | null)?.[errorName];
  return (
    <fieldset aria-describedby={problem ? id : undefined}>
      <legend>
        {legend} {optional && <span className="optional">{t("common.optional")}</span>}
      </legend>
      {problem && (
        <p className="field-error" id={id}>
          {problem}
        </p>
      )}
      <div className={columns ? "choices" : "rows"}>{children}</div>
    </fieldset>
  );
}

type CheckProps = {
  label: string;
  hint?: string;
  name?: string;
  value?: string;
  defaultSelected?: boolean;
  isSelected?: boolean;
  onChange?: (on: boolean) => void;
  isDisabled?: boolean;
};

export function CheckField({ label, hint, ...props }: CheckProps) {
  return (
    <Checkbox {...props} className="check">
      <span className="box" aria-hidden />
      <span>
        {label}
        {hint && <span className="hint">{hint}</span>}
      </span>
    </Checkbox>
  );
}
