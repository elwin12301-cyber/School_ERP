import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import english from "./locales/en/common.json";

// Adding locales/<language>/common.json is all that a new language needs. English fills any gap.
const files = import.meta.glob<{ default: object }>("./locales/*/common.json");

function describePage(language: string) {
  document.documentElement.lang = language;
  document.documentElement.dir = i18n.dir(language);
}

export async function startTranslations() {
  i18n.on("languageChanged", describePage);
  await i18n.use(initReactI18next).init({
    lng: "en",
    fallbackLng: "en",
    defaultNS: "common",
    resources: { en: { common: english } },
    interpolation: { escapeValue: false }, // React already escapes text
  });
  return i18n;
}

export async function showLanguage(language: string) {
  const load = files[`./locales/${language}/common.json`];
  if (!load) return i18n.changeLanguage("en");
  if (!i18n.hasResourceBundle(language, "common")) {
    i18n.addResourceBundle(language, "common", (await load()).default);
  }
  return i18n.changeLanguage(language);
}
