import { useTranslation } from "react-i18next";

export function useDates() {
  const { i18n } = useTranslation();
  // Indian order (29 Dec 2026) in whichever language is shown.
  const locale = `${i18n.language}-IN`;
  const long = new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" });
  const day = new Intl.DateTimeFormat(locale, { dateStyle: "medium" });
  return {
    long: (value: string) => long.format(new Date(value)),
    day: (value: string) => day.format(new Date(value)),
  };
}
