import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useOrganizationContext, useRestartSession } from "../../app/session";
import { Button, Form, Page, TextField } from "../../components";
import { GoogleButton } from "./GoogleButton";
import { BlockedAdvice } from "./recovery/BlockedAdvice";

export function SignIn() {
  const { t } = useTranslation();
  const restart = useRestartSession();
  const google = useOrganizationContext().data?.google_enabled;
  const signIn = useAction(async (identifier: string, password: string) => {
    await send(api.POST("/auth/sign-in", { body: { identifier, password } }));
    await restart();
  });
  return (
    <Page title={t("signIn.title")}>
      <Form
        error={signIn.error}
        onSubmit={(v) => void signIn.run((v.identifier ?? "").trim(), v.password ?? "")}
      >
        {signIn.error?.code === "account_blocked" && <BlockedAdvice />}
        <TextField
          name="identifier"
          label={t("signIn.identifier")}
          autoComplete="username"
          autoCapitalize="none"
          spellCheck="false"
          isRequired
          maxLength={254}
        />
        <TextField
          name="password"
          type="password"
          label={t("signIn.password")}
          autoComplete="current-password"
          isRequired
          maxLength={128}
        />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={signIn.pending}>
            {t("signIn.action")}
          </Button>
        </div>
      </Form>
      {google && <GoogleButton purpose="sign_in" label={t("google.signIn")} />}
      <p>
        <Link to="/forgot-password">{t("signIn.forgot")}</Link>
      </p>
    </Page>
  );
}
