import { useTranslation } from "react-i18next";

/** The date where the person is, as the API writes it. */
export const today = () => new Date().toLocaleDateString("sv-SE");

/** The same day one year later. 29 February becomes 28 February. */
export const nextYear = (value: string) =>
  `${Number(value.slice(0, 4)) + 1}${value.slice(4).replace("-02-29", "-02-28")}`;

export function useDates() {
  const { i18n } = useTranslation();
  // Indian order (29 Dec 2026) in whichever language is shown.
  const locale = `${i18n.language}-IN`;
  const long = new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" });
  const day = new Intl.DateTimeFormat(locale, { dateStyle: "medium" });
  // A date without a time is the same day everywhere, so it must not move with the time zone.
  const date = new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeZone: "UTC" });
  return {
    date: (value: string) => date.format(new Date(value)),
    range: (from: string, to: string) => date.formatRange(new Date(from), new Date(to)),
    long: (value: string) => long.format(new Date(value)),
    day: (value: string) => day.format(new Date(value)),
  };
}
