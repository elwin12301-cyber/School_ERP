import { useTranslation } from "react-i18next";

import { TextField } from "../../components";

/** One field with a "show" button. The server gives the reason if a password is refused. */
export function NewPassword() {
  const { t } = useTranslation();
  return (
    <TextField
      name="new_password"
      type="password"
      label={t("password.new")}
      hint={t("password.rule")}
      autoComplete="new-password"
      isRequired
      minLength={12}
      maxLength={128}
    />
  );
}
