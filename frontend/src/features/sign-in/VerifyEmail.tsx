import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation } from "react-router";

import { api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, Form, LinkButton, Page } from "../../components";
import { tokenFrom } from "./AcceptInvitation";

/** Needs a click, because email scanners open links by themselves. */
export function VerifyEmail() {
  const { t } = useTranslation();
  const token = tokenFrom(useLocation().hash);
  const [done, setDone] = useState(false);
  const verify = useAction(() => send(api.POST("/auth/email/verify", { body: { token } })), {
    refresh: ["session"],
    onDone: () => setDone(true),
  });
  if (done) {
    return (
      <Page title={t("verifyEmail.done")}>
        <div>
          <LinkButton to="/" kind="primary">
            {t("common.continue")}
          </LinkButton>
        </div>
      </Page>
    );
  }
  return (
    <Page title={t("verifyEmail.title")}>
      <Form error={verify.error} onSubmit={() => void verify.run()}>
        <p>{t("verifyEmail.text")}</p>
        <div className="actions">
          <Button type="submit" kind="primary" isPending={verify.pending}>
            {t("verifyEmail.action")}
          </Button>
        </div>
      </Form>
    </Page>
  );
}
