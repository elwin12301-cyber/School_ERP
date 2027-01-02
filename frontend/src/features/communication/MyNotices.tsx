import { useTranslation } from "react-i18next";

import { Page } from "../../components";
import { NewsList, Receiving } from "./NewsList";

export function MyNotices() {
  const { t } = useTranslation();
  return (
    <Page title={t("comm.mine.title")}>
      <NewsList who="me" />
      <Receiving who="me" />
    </Page>
  );
}
