import { useTranslation } from "react-i18next";

import { EmptyState, LinkButton, Page, Section } from "../components";
import { MyAttendance } from "../features/attendance/MyAttendance";
import { MyTeaching } from "../features/academics/MyTeaching";
import { AssignmentList } from "../features/users/AssignmentList";
import { Figures, Shortcuts } from "./Dashboard";
import { usePermissions } from "./permissions";
import { useMe } from "./session";

export function Overview() {
  const { t } = useTranslation();
  const me = useMe();
  const { can, canAnywhere } = usePermissions();
  return (
    <Page title={t("overview.title", { name: me.full_name })}>
      <Figures />
      <Shortcuts />
      <MyAttendance />
      <MyTeaching />
      <Section title={t("overview.roles")}>
        {me.assignments.length ? (
          <AssignmentList assignments={me.assignments} />
        ) : (
          <EmptyState>{t("overview.noRoles")}</EmptyState>
        )}
      </Section>
      {(canAnywhere("user.invite") || canAnywhere("academic.manage") || can("school.manage") || can("platform.organizations")) && (
        <Section title={t("overview.start")}>
          <div className="actions">
            {can("platform.organizations") && (
              <LinkButton to="/customers/new" kind="primary">
                {t("platform.onboard")}
              </LinkButton>
            )}
            {canAnywhere("user.invite") && (
              <LinkButton to="/staff/new" kind="primary">
                {t("users.add")}
              </LinkButton>
            )}
            {canAnywhere("academic.manage") && <LinkButton to="/academics">{t("overview.academics")}</LinkButton>}
            {can("school.manage") && <LinkButton to="/schools">{t("overview.schools")}</LinkButton>}
          </div>
        </Section>
      )}
    </Page>
  );
}
