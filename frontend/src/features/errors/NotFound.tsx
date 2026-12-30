import { useTranslation } from "react-i18next";

import { LinkButton, Page } from "../../components";

/** The same screen for missing items and items the person may not see. */
export function NotFound({ whole = false }: { whole?: boolean }) {
  const { t } = useTranslation();
  if (whole) {
    return (
      <main className="entry">
        <div className="sheet">
          <Page title={t("notFound.addressTitle")}>
            <p>{t("notFound.address")}</p>
          </Page>
        </div>
      </main>
    );
  }
  return (
    <Page title={t("notFound.title")}>
      <p>{t("notFound.text")}</p>
      <div>
        <LinkButton to="/">{t("notFound.home")}</LinkButton>
      </div>
    </Page>
  );
}
