import { useTranslation } from "react-i18next";

import type { PortalLetter } from "../../api/client";
import { useDates } from "../../app/dates";
import { Button, Notice, Page } from "../../components";

/** Letters to print, each on its own sheet. They name the children by first name only. */
export function Letters({ letters, onClose }: { letters: PortalLetter[]; onClose: () => void }) {
  const { t } = useTranslation();
  const dates = useDates();
  return (
    <Page
      title={t("portalAccess.letter.title", { count: letters.length })}
      actions={
        <>
          <Button kind="primary" onPress={() => window.print()}>
            {t("portalAccess.letter.print")}
          </Button>
          <Button onPress={onClose}>{t("common.back")}</Button>
        </>
      }
    >
      <div className="no-print">
        <Notice>{t("portalAccess.letter.once")}</Notice>
      </div>
      {letters.map((l) => (
        <article key={l.guardian_id} className="issued receipt letter" aria-label={t("portalAccess.letter.for", { name: l.guardian_name })}>
          <h2>{l.school_name}</h2>
          <p>{t("portalAccess.letter.dear", { name: l.guardian_name })}</p>
          <p>{t("portalAccess.letter.text", { children: l.children.join(", ") })}</p>
          <ol>
            <li>
              {t("portalAccess.letter.open")} <strong dir="ltr">{l.address}</strong>
            </li>
            <li>
              {t("portalAccess.letter.code")} <output dir="ltr">{l.code}</output>
            </li>
            <li>{t("portalAccess.letter.digits")}</li>
            <li>
              {t("portalAccess.letter.choose")} <strong dir="ltr">{l.username}</strong>
            </li>
          </ol>
          <p>{t("portalAccess.letter.until", { date: dates.day(l.expires_at) })}</p>
          <p>{t("portalAccess.letter.private")}</p>
        </article>
      ))}
    </Page>
  );
}
