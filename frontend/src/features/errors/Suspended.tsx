import { useTranslation } from "react-i18next";

import { Page } from "../../components";

export function Suspended() {
  const { t } = useTranslation();
  return (
    <main className="entry">
      <div className="sheet">
        <Page title={t("suspended.title")}>
          <p>{t("suspended.text")}</p>
          <p>{t("suspended.help")}</p>
        </Page>
      </div>
    </main>
  );
}
