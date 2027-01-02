import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { useOrganizationContext } from "../../app/session";

/** The frame of the pages that a family sees without an account. */
export function ApplyShell({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const organization = useOrganizationContext().data;
  return (
    <div className="apply">
      <a className="skip" href="#content">
        {t("nav.skip")}
      </a>
      <header className="apply-board">
        <p className="entry-name">{organization?.name}</p>
      </header>
      <main id="content" className="sheet apply-sheet">
        {children}
      </main>
    </div>
  );
}
