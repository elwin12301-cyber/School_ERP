import { useTranslation } from "react-i18next";

import { Copyable, Details, Notice } from "../../components";

export function TemporaryPassword({ username, password }: { username: string; password: string }) {
  const { t } = useTranslation();
  return (
    <Notice>
      <p>{t("users.temporaryText")}</p>
      <Details items={[[t("users.username"), username]]} />
      <Copyable value={password} label={t("users.temporaryPassword")} />
    </Notice>
  );
}
