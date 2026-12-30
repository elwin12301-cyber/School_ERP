import { useTranslation } from "react-i18next";

import { api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useMe, useOrganizationContext } from "../../app/session";
import { Button, Details, Form, Page, Section, SelectField, TextField } from "../../components";
import { useLanguages } from "../../app/languages";
import { NewPassword } from "../sign-in/NewPassword";
import { GoogleLink } from "./GoogleLink";
import { MfaSettings } from "./security/MfaSettings";
import { RecentSignIns } from "./security/RecentSignIns";
import { Sessions } from "./security/Sessions";

export function AccountPage() {
  const { t } = useTranslation();
  const me = useMe();
  const context = useOrganizationContext().data;
  return (
    <Page title={t("account.title")}>
      <ProfileForm key={`${me.full_name}|${me.language}`} />
      <EmailForm key={me.email} />
      <PasswordForm />
      <MfaSettings />
      {(context?.google_enabled || me.google_linked) && <GoogleLink />}
      <Sessions />
      <RecentSignIns />
    </Page>
  );
}

function ProfileForm() {
  const { t } = useTranslation();
  const me = useMe();
  const languages = useLanguages();
  const fallback = useOrganizationContext().data?.default_language ?? "en";
  const save = useAction(
    (full_name: string, language: string) =>
      send(api.PATCH("/me", { body: { full_name, language } })),
    { refresh: ["session"], success: t("account.saved") },
  );
  return (
    <Section title={t("account.details")}>
      <Details items={[[t("users.username"), me.username]]} />
      <Form error={save.error} onSubmit={(v) => void save.run(v.full_name ?? "", v.language ?? "en")}>
        <TextField
          name="full_name"
          label={t("users.fullName")}
          defaultValue={me.full_name}
          autoComplete="name"
          isRequired
          maxLength={200}
        />
        <SelectField
          name="language"
          label={t("account.language")}
          hint={t("account.languageHint")}
          defaultValue={me.language ?? fallback}
          options={languages}
        />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("account.save")}
          </Button>
        </div>
      </Form>
    </Section>
  );
}

function EmailForm() {
  const { t } = useTranslation();
  const me = useMe();
  const save = useAction((email: string) => send(api.PATCH("/me", { body: { email } })), {
    refresh: ["session"],
    success: t("account.emailSent"),
  });
  return (
    <Section title={t("account.email")}>
      <p>
        {!me.email && t("account.noEmail")}
        {me.email && t(me.email_verified ? "account.emailVerified" : "account.emailWaiting", { email: me.email })}
      </p>
      <Form error={save.error} onSubmit={(v) => void save.run((v.email ?? "").trim())}>
        <TextField
          name="email"
          type="email"
          label={t("account.newEmail")}
          hint={t("account.emailHint")}
          autoComplete="email"
          isRequired
        />
        <div className="actions">
          <Button type="submit" isPending={save.pending}>
            {t("account.changeEmail")}
          </Button>
        </div>
      </Form>
    </Section>
  );
}

function PasswordForm() {
  const { t } = useTranslation();
  const me = useMe();
  const save = useAction(
    (new_password: string) => send(api.PUT("/me/password", { body: { new_password } })),
    { refresh: ["session", "sessions"], success: t("account.passwordSaved") },
  );
  return (
    <Section title={t("account.password")}>
      <p>{t(me.has_password ? "account.passwordText" : "account.noPassword")}</p>
      <Form error={save.error} onSubmit={(v) => void save.run(v.new_password ?? "")}>
        <NewPassword />
        <div className="actions">
          <Button type="submit" isPending={save.pending}>
            {t("password.save")}
          </Button>
        </div>
      </Form>
    </Section>
  );
}
