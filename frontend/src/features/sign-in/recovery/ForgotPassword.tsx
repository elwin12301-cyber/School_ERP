import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, send } from "../../../api/client";
import { useAction } from "../../../app/actions";
import { Button, Form, Page, TextField } from "../../../components";

export function ForgotPassword() {
  const { t } = useTranslation();
  const [sent, setSent] = useState(false);
  const request = useAction(
    (identifier: string) => send(api.POST("/auth/password/forgot", { body: { identifier } })),
    { onDone: () => setSent(true) },
  );
  if (sent) {
    return (
      <Page key="sent" title={t("recovery.sentTitle")}>
        <p>{t("recovery.sentText")}</p>
        <p>{t("recovery.noEmail")}</p>
        <p>
          <Link to="/">{t("recovery.back")}</Link>
        </p>
      </Page>
    );
  }
  return (
    <Page key="ask" title={t("recovery.title")}>
      <Form error={request.error} onSubmit={(v) => void request.run((v.identifier ?? "").trim())}>
        <TextField
          name="identifier"
          label={t("signIn.identifier")}
          autoComplete="username"
          autoCapitalize="none"
          isRequired
          maxLength={254}
        />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={request.pending}>
            {t("recovery.send")}
          </Button>
        </div>
      </Form>
      <p>{t("recovery.noEmail")}</p>
      <p>
        <Link to="/">{t("recovery.back")}</Link>
      </p>
    </Page>
  );
}
