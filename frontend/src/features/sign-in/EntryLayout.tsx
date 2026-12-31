import { Trans, useTranslation } from "react-i18next";
import { Outlet } from "react-router";

import { useOrganizationContext } from "../../app/session";
import { SchoolPicture } from "./SchoolPicture";

/** "Sunrise Trust (demo)" becomes ST. Shown until a school uploads its logo. */
const initials = (name: string) =>
  [...name.matchAll(/(?<![\p{L}\p{M}(])\p{L}\p{M}*/gu)]
    .slice(0, 2)
    .map(([letter]) => letter.toUpperCase())
    .join("");

/** Always shows whose sign-in page this is, with its real address. */
export function EntryLayout() {
  const { t } = useTranslation();
  const organization = useOrganizationContext().data;
  return (
    <main className="entry">
      <div className="entry-school">
        <div className="entry-brand">
          {organization?.logo_url ? (
            <img src={organization.logo_url} alt="" />
          ) : (
            <span className="crest" aria-hidden="true">
              {initials(organization?.name ?? "")}
            </span>
          )}
          <div>
            <div className="entry-name">{organization?.name}</div>
            <p>{t("signIn.about")}</p>
          </div>
        </div>
        <SchoolPicture />
      </div>
      <div className="entry-form">
        <div className="entry-column">
          <Outlet />
          <p className="entry-address">
            <Trans i18nKey="signIn.addressAdvice" values={{ address: window.location.host }} components={{ b: <strong dir="ltr" /> }} />
          </p>
        </div>
      </div>
    </main>
  );
}
