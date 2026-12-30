import { useTranslation } from "react-i18next";

import { api, ApiError, type Organization, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, CheckField, Form, Section, TextField } from "../../components";

export function GoogleSettings({ organization }: { organization: Organization }) {
  const { t } = useTranslation();
  const save = useAction(
    (enabled: boolean, domains: string) => {
      const google_domains = domains.split(/[\s,]+/).filter(Boolean);
      return send(api.PATCH("/organization", { body: { google_enabled: enabled, google_domains } }));
    },
    { refresh: ["organization", "context"], success: t("googleSettings.saved") },
  );
  // A bad domain is reported by its position in the list, but there is only one field.
  const failed = save.error;
  const badDomain = Object.keys(failed?.fields ?? {}).some((k) => k.startsWith("google_domains."));
  const error =
    failed && badDomain
      ? new ApiError(failed.status, failed.code, failed.message, { google_domains: "domain" })
      : failed;
  return (
    <Section title={t("googleSettings.title")}>
      <Form error={error} onSubmit={(v) => void save.run(v.google_enabled === "on", v.google_domains ?? "")}>
        <CheckField name="google_enabled" value="on" label={t("googleSettings.allow")} hint={t("googleSettings.allowHint")} defaultSelected={organization.google_enabled} />
        <TextField name="google_domains" label={t("googleSettings.domains")} hint={t("googleSettings.domainsHint")} defaultValue={organization.google_domains.join(", ")} />
        <div className="actions">
          <Button type="submit" isPending={save.pending}>
            {t("googleSettings.save")}
          </Button>
        </div>
      </Form>
    </Section>
  );
}
