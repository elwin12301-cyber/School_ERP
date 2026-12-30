import { useTranslation } from "react-i18next";

const CODES = ["en", "ta", "hi", "te", "kn", "ml", "mr", "bn", "gu", "pa", "ur"];

/** Every language the server accepts, each named in its own script. */
export function useLanguages() {
  useTranslation();
  return CODES.map((value) => ({
    value,
    label: new Intl.DisplayNames([value], { type: "language" }).of(value) ?? value,
  }));
}
