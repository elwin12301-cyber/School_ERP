import { useTranslation } from "react-i18next";
import { Outlet } from "react-router";

import { useOrganizationContext } from "../../app/session";

/** Always shows whose sign-in page this is, with its real address, before asking for a password. */
export function EntryLayout() {
  const { t } = useTranslation();
  const organization = useOrganizationContext().data;
  return (
    <main className="entry">
      <div className="sheet">
        <div className="brand">
          {organization?.logo_url && <img src={organization.logo_url} alt="" />}
          <div>{organization?.name}</div>
          <div className="address" dir="ltr">
            {window.location.host}
          </div>
        </div>
        <Outlet />
      </div>
      <p>{t("signIn.addressAdvice")}</p>
    </main>
  );
}
