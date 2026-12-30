import { useTranslation } from "react-i18next";

import { api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useRestartSession } from "../../app/session";
import { Button, Form, Page, TextField } from "../../components";

export function VerifyCode() {
  const { t } = useTranslation();
  const restart = useRestartSession();
  const verify = useAction(async (code: string) => {
    await send(api.POST("/auth/mfa/verify", { body: { code } }));
    await restart();
  });
  return (
    <Page title={t("mfa.verifyTitle")}>
      <Form error={verify.error} onSubmit={(v) => void verify.run((v.code ?? "").trim())}>
        <TextField
          name="code"
          label={t("mfa.code")}
          hint={t("mfa.verifyHint")}
          autoComplete="one-time-code"
          isRequired
          minLength={6}
          maxLength={32}
          autoFocus
        />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={verify.pending}>
            {t("mfa.verifyAction")}
          </Button>
        </div>
      </Form>
    </Page>
  );
}
