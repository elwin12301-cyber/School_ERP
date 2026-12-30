import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { useErrorText } from "../../app/actions";
import { usePermissions } from "../../app/permissions";
import { LinkButton, Loading, Notice, Page, Section, Status } from "../../components";
import { useRoles } from "../users/AssignmentFields";

export function RolesPage() {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const { can } = usePermissions();
  const roles = useRoles();
  const list = (standard: boolean) => (
    <ul className="plain">
      {roles.data
        ?.filter((r) => r.standard === standard)
        .map((role) => (
          <li key={role.id}>
            <span>
              <Link to={`/roles/${role.id}`}>{role.name}</Link>{" "}
              {role.status === "inactive" && <Status value="inactive" />}
              {role.description && <span className="hint">{role.description}</span>}
            </span>
            <span className="muted">{t("roles.count", { count: role.permissions.length })}</span>
          </li>
        ))}
    </ul>
  );
  return (
    <Page
      title={t("roles.title")}
      actions={
        can("role.manage") && (
          <LinkButton to="/roles/new" kind="primary">
            {t("roles.add")}
          </LinkButton>
        )
      }
    >
      {roles.isPending && <Loading />}
      {roles.error && <Notice kind="error">{errorText(roles.error)}</Notice>}
      {roles.data && (
        <>
          <Section title={t("roles.custom")}>
            {roles.data.some((r) => !r.standard) ? list(false) : <p className="muted">{t("roles.none")}</p>}
          </Section>
          <Section title={t("roles.standard")}>
            <p className="muted">{t("roles.standardText")}</p>
            {list(true)}
          </Section>
        </>
      )}
    </Page>
  );
}
