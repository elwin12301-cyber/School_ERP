import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type PlatformOrganization, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useLanguages } from "../../app/languages";
import { Button, Form, LinkButton, Page, Section, SelectField, TextField } from "../../components";

/** The address customers use: this page's address with "admin" replaced. */
export const customerHost = (slug: string) => window.location.host.replace(/^[^.]+/, slug);

export function OnboardPage() {
  const { t } = useTranslation();
  const languages = useLanguages();
  const key = useRef(crypto.randomUUID());
  const [created, setCreated] = useState<PlatformOrganization | null>(null);
  const onboard = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/platform/organizations", {
          params: { header: { "Idempotency-Key": key.current } },
          body: {
            name: v.name ?? "",
            slug: (v.slug ?? "").trim(),
            school_name: v.school_name ?? "",
            campus_name: v.campus_name ?? "",
            default_language: v.default_language,
            administrator: {
              full_name: v["administrator.full_name"] ?? "",
              username: v["administrator.username"] ?? "",
              email: (v["administrator.email"] ?? "").trim(),
            },
          },
        }),
      ),
    { refresh: ["customers"], onDone: setCreated },
  );
  if (created) {
    return (
      <Page key="done" title={t("platform.onboarded", { name: created.name })}>
        <p>
          {t("platform.onboardedText", {
            address: customerHost(created.slug),
            email: created.administrators[0]?.email,
          })}
        </p>
        <div className="actions">
          <LinkButton to={`/customers/${created.id}`} kind="primary">
            {t("platform.open")}
          </LinkButton>
          <LinkButton to="/customers">{t("platform.back")}</LinkButton>
        </div>
      </Page>
    );
  }
  return (
    <Page key="form" title={t("platform.onboard")}>
      <Form error={onboard.error} onSubmit={(v) => void onboard.run(v)}>
        <TextField name="name" label={t("platform.organizationName")} hint={t("platform.organizationHint")} isRequired maxLength={200} />
        <TextField
          name="slug"
          label={t("platform.address")}
          hint={t("platform.addressHint")}
          suffix={`.${customerHost("").replace(/^\./, "")}`}
          isRequired
          minLength={3}
          maxLength={63}
          autoCapitalize="none"
          spellCheck="false"
        />
        <TextField name="school_name" label={t("platform.firstSchool")} isRequired maxLength={200} />
        <TextField name="campus_name" label={t("schools.firstCampus")} hint={t("schools.firstCampusHint")} isRequired maxLength={200} />
        <SelectField name="default_language" label={t("organization.language")} defaultValue="en" options={languages} />
        <Section title={t("platform.firstAdministrator")}>
          <p className="muted">{t("platform.administratorText")}</p>
          <TextField name="administrator.full_name" label={t("users.fullName")} isRequired maxLength={200} />
          <TextField name="administrator.username" label={t("users.username")} hint={t("users.usernameHint")} isRequired minLength={3} maxLength={64} autoCapitalize="none" />
          <TextField name="administrator.email" type="email" label={t("users.email")} isRequired />
        </Section>
        <div className="actions">
          <Button type="submit" kind="primary" isPending={onboard.pending}>
            {t("platform.onboard")}
          </Button>
          <LinkButton to="/customers">{t("common.cancel")}</LinkButton>
        </div>
      </Form>
    </Page>
  );
}
