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
  const { data: organization } = useOrganizationContext();
  const google = organization?.google_enabled;
  const demo = organization?.demo;
  const signIn = useAction(async (identifier: string, password: string) => {
    await send(api.POST("/auth/sign-in", { body: { identifier, password } }));
    await restart();
  });
  return (
    <Page title={t("signIn.title")}>
      <p className="entry-lead">{t("signIn.text")}</p>
      <Form
        key={demo ? "demo" : "own"}
        error={signIn.error}
        onSubmit={(v) => void signIn.run((v.identifier ?? "").trim(), v.password ?? "")}
      >
        {signIn.error?.code === "account_blocked" && <BlockedAdvice />}
        <TextField
          name="identifier"
          defaultValue={demo?.username}
          label={t("signIn.identifier")}
          autoComplete="username"
          autoCapitalize="none"
          spellCheck="false"
          isRequired
          maxLength={254}
        />
        <TextField
          name="password"
          defaultValue={demo?.password}
          type="password"
          label={t("signIn.password")}
          autoComplete="current-password"
          isRequired
          maxLength={128}
        />
        <p className="entry-forgot">
          <Link to="/forgot-password">{t("signIn.forgot")}</Link>
        </p>
        <div className="actions">
          <Button type="submit" kind="primary" isPending={signIn.pending}>
            {t("signIn.action")}
          </Button>
        </div>
      </Form>
      <p>
        <Link to="/letter">{t("letter.have")}</Link>
      </p>
      {google && <GoogleButton purpose="sign_in" label={t("google.signIn")} />}
    </Page>
  );
}
