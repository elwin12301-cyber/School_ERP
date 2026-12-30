import { useTranslation } from "react-i18next";

export function BlockedAdvice() {
  const { t } = useTranslation();
  return <p>{t("recovery.blocked")}</p>;
}
