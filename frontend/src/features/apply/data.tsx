import { useTranslation } from "react-i18next";

/** Ages are whole months everywhere. Only here do they become years and months. */
export function useAge() {
  const { t } = useTranslation();
  return (months: number) =>
    months % 12
      ? t("apply.age.both", { years: Math.floor(months / 12), months: months % 12 })
      : t("apply.age.years", { count: months / 12 });
}

export function fileBody(kind: string, file: File) {
  const form = new FormData();
  form.append("kind", kind);
  form.append("file", file);
  return { body: form as never, bodySerializer: () => form };
}
