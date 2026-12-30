import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { FileTrigger } from "react-aria-components";

import { api, ApiError, type Organization, send } from "../../api/client";
import { useAction, useErrorText } from "../../app/actions";
import { useLanguages } from "../../app/languages";
import { usePermissions } from "../../app/permissions";
import { Button, Details, Form, Loading, Notice, Page, Section, SelectField, TextField } from "../../components";
import { GoogleSettings } from "./GoogleSettings";

export function OrganizationPage() {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const { can } = usePermissions();
  const organization = useQuery({ queryKey: ["organization"], queryFn: () => send(api.GET("/organization")) });
  const data = organization.data;
  return (
    <Page title={t("organization.title")}>
      {organization.isPending && <Loading />}
      {organization.error && <Notice kind="error">{errorText(organization.error)}</Notice>}
      {data && <Details items={[[t("organization.address"), <span dir="ltr">{window.location.host}</span>]]} />}
      {data && can("organization.update") && (
        <>
          <SettingsForm organization={data} />
          <Logo organization={data} />
          <GoogleSettings organization={data} />
        </>
      )}
      {data && !can("organization.update") && (
        <Details
          items={[
            [t("organization.name"), data.name],
            [t("organization.timeZone"), data.time_zone],
          ]}
        />
      )}
    </Page>
  );
}

function SettingsForm({ organization }: { organization: Organization }) {
  const { t } = useTranslation();
  const languages = useLanguages();
  const zones = Intl.supportedValuesOf("timeZone");
  if (!zones.includes(organization.time_zone)) zones.unshift(organization.time_zone);
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.PATCH("/organization", {
          body: {
            name: v.name,
            default_language: v.default_language,
            time_zone: v.time_zone,
            idle_minutes: Number(v.idle_minutes),
            max_session_minutes: Number(v.max_session_hours) * 60,
          },
        }),
      ),
    { refresh: ["organization", "context"], success: t("organization.saved") },
  );
  return (
    <Form error={save.error} onSubmit={(v) => void save.run(v)}>
      <TextField name="name" label={t("organization.name")} defaultValue={organization.name} isRequired maxLength={200} />
      <SelectField name="default_language" label={t("organization.language")} hint={t("account.languageHint")} defaultValue={organization.default_language} options={languages} />
      <SelectField name="time_zone" label={t("organization.timeZone")} defaultValue={organization.time_zone} options={zones.map((z) => ({ value: z, label: z.replaceAll("_", " ") }))} />
      <SelectField
        name="idle_minutes"
        label={t("organization.idle")}
        hint={t("organization.idleHint")}
        defaultValue={organization.idle_minutes}
        options={options([5, 10, 15, 20, 30, 45, 60], organization.idle_minutes).map((n) => ({
          value: String(n),
          label: t("organization.minutes", { count: n }),
        }))}
      />
      <SelectField
        name="max_session_hours"
        label={t("organization.longest")}
        hint={t("organization.longestHint")}
        defaultValue={organization.max_session_minutes / 60}
        options={options([1, 2, 4, 6, 8, 10, 12], organization.max_session_minutes / 60).map((n) => ({
          value: String(n),
          label: t("organization.hours", { count: n }),
        }))}
      />
      <div className="actions">
        <Button type="submit" kind="primary" isPending={save.pending}>
          {t("organization.save")}
        </Button>
      </div>
    </Form>
  );
}

/** Usual choices, plus the current value if it is something else. */
const options = (usual: number[], current: number) =>
  [...new Set([...usual, current])].sort((a, b) => a - b);

function Logo({ organization }: { organization: Organization }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const upload = useAction(
    (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return send(api.PUT("/organization/logo", { body: form as never, bodySerializer: () => form }));
    },
    { refresh: ["organization", "context"], success: t("organization.logoSaved") },
  );
  const reason = upload.error instanceof ApiError ? upload.error.fields.file : undefined;
  return (
    <Section title={t("organization.logo")}>
      <p>{t(organization.logo_url ? "organization.logoSet" : "organization.logoNone")}</p>
      <p className="hint">{t("organization.logoHint")}</p>
      {upload.error && (
        <Notice kind="error">{reason ? t(`fieldErrors.${reason}`) : errorText(upload.error)}</Notice>
      )}
      <div>
        <FileTrigger
          acceptedFileTypes={["image/png", "image/jpeg", "image/webp"]}
          onSelect={(files) => files?.[0] && void upload.run(files[0])}
        >
          <Button isPending={upload.pending}>{t("organization.logoChoose")}</Button>
        </FileTrigger>
      </div>
    </Section>
  );
}
