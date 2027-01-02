import { type ReactNode, useState } from "react";
import { useTranslation } from "react-i18next";
import { NavLink } from "react-router";

import { api, send } from "../api/client";
import { Button } from "../components";
import { Icon, iconFor } from "../components/Icon";
import { useFamily } from "../features/family/data";
import { useMyStaffRecord } from "../features/hr/data";
import { useMyLibrary } from "../features/library/MyLibraryPage";
import { useMyTrips } from "../features/transport/TripsPage";
import { useAction } from "./actions";
import { usePermissions } from "./permissions";
import { useMe, useOrganizationContext, useRestartSession } from "./session";

const LINKS = [
  ["customers", "platform.organizations"],
  ["platform-activity", "platform.audit"],
  ["applications", "admission.view"],
  ["applicant-fees", "admission.fee"],
  ["staff-records", "hr.view"],
  ["students", "student.view"],
  ["attendance", "attendance.view"],
  ["exams", "exam.view"],
  ["fees", "fee.view"],
  ["academics", "academic.view"],
  ["staff", "user.view"],
  ["roles", "role.view"],
  ["schools", "school.view"],
  ["organization", "organization.view"],
  ["activity", "audit.view"],
] as const;

export function Navigation({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const me = useMe();
  const { canAnywhere } = usePermissions();
  const organization = useOrganizationContext().data;
  const restart = useRestartSession();
  const signOut = useAction(() => send(api.POST("/auth/sign-out")), { onDone: () => void restart() });
  const [open, setOpen] = useState(false);
  const guardian = me.kind === "guardian";
  const kids = useFamily(guardian).data?.children ?? [];
  const employed = useMyStaffRecord(!guardian).isSuccess;
  // Crew see the link only on days they have a trip.
  const office = canAnywhere("transport.view");
  const crew = useMyTrips(!guardian && !office && canAnywhere("trip.mark")).data?.items.length;
  const transport: [string, string][] = office
    ? [
        ["/transport", t("nav.transport")],
        ["/transport/routes", t("nav.routes")],
        ["/transport/trips", t("nav.trips")],
      ]
    : crew
      ? [["/transport/trips", t("nav.trips")]]
      : [];
  if (canAnywhere("transport.manage") || canAnywhere("transport.fees")) transport.push(["/transport/setup", t("nav.transportSetup")]);
  // Staff see their own page once there is something on it.
  const own = useMyLibrary(employed).data;
  const borrows = Boolean(own && (own.loans.length || own.charges.length || own.digital.length));
  const library: [string, string][] = borrows ? [["/my-library", t("nav.myLibrary")]] : [];
  if (canAnywhere("library.lend") || canAnywhere("library.approve")) library.push(["/library", t("nav.libraryDesk")]);
  if (canAnywhere("library.view")) library.push(["/library/catalogue", t("nav.libraryCatalogue")], ["/library/reports", t("nav.libraryReports")]);
  if (canAnywhere("library.manage") || canAnywhere("library.approve")) library.push(["/library/stock", t("nav.libraryStock")]);
  if (canAnywhere("library.manage")) library.push(["/library/setup", t("nav.librarySetup")]);
  const links: [string, string][] = guardian
    ? [...kids.map((c): [string, string] => [`/family/${c.student_id}`, c.full_name]), ["/news", t("nav.news")]]
    : [
        ...(employed ? [["/my-record", t("nav.my-record")] as [string, string]] : []),
        // The operator of the platform belongs to no school, so no school writes to them.
        ...(canAnywhere("platform.organizations") || canAnywhere("platform.audit")
          ? []
          : [["/notices", t("nav.notices")] as [string, string]]),
        ...(canAnywhere("circular.send") || canAnywhere("circular.section")
          ? [["/circulars", t("nav.circulars")] as [string, string]]
          : []),
        ...(canAnywhere("message.converse") || canAnywhere("message.oversee")
          ? [["/messages", t("nav.messages")] as [string, string]]
          : []),
        ...(canAnywhere("payroll.prepare") || canAnywhere("payroll.approve")
          ? [["/payroll", t("nav.payroll")] as [string, string]]
          : []),
        ...transport,
        ...library,
        ...LINKS.filter(([, code]) => canAnywhere(code)).map(([path]): [string, string] => [`/${path}`, t(`nav.${path}`)]),
      ];

  return (
    <div className="shell">
      <a className="skip" href="#content">
        {t("nav.skip")}
      </a>
      <div className="board">
        <div className="board-top">
          <div className="brand">
            {organization?.logo_url ? (
              <img src={organization.logo_url} alt={organization.name} />
            ) : (
              organization?.name
            )}
          </div>
          <div className="menu-button">
            <Button aria-expanded={open} onPress={() => setOpen(!open)}>
              {t("nav.menu")}
            </Button>
          </div>
        </div>
        <nav aria-label={t("nav.label")} className={open ? "open" : undefined}>
          <ul>
            {/* With one child, the overview is the page of that child. */}
            {!(guardian && kids.length === 1) && (
              <li>
                <NavLink to="/" end onClick={() => setOpen(false)}>
                  <Icon name="home" />
                  {t("nav.overview")}
                </NavLink>
              </li>
            )}
            {links.map(([path, label]) => (
              <li key={path}>
                <NavLink to={path} onClick={() => setOpen(false)}>
                  <Icon name={iconFor(path)} />
                  {label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
      </div>
      <div className="who">
        <NavLink to="/account">{t("nav.account", { name: me.full_name })}</NavLink>
        <Button kind="quiet" isPending={signOut.pending} onPress={() => void signOut.run()}>
          {t("nav.signOut")}
        </Button>
      </div>
      <main id="content" tabIndex={-1}>
        <div className="sheet">{children}</div>
      </main>
    </div>
  );
}
