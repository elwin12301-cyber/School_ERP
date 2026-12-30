import { useTranslation } from "react-i18next";
import { Link, useLocation, useNavigate } from "react-router";

import { api, send } from "../../../api/client";
import { useAction } from "../../../app/actions";
import { useRestartSession } from "../../../app/session";
import { Button, Form, Page } from "../../../components";
import { tokenFrom } from "../AcceptInvitation";
import { NewPassword } from "../NewPassword";

export function ResetPassword() {
  const { t } = useTranslation();
  const token = tokenFrom(useLocation().hash);
  const navigate = useNavigate();
  const restart = useRestartSession();
  const reset = useAction(
    async (new_password: string) => {
      await send(api.POST("/auth/password/reset", { body: { token, new_password } }));
      await restart();
      await navigate("/", { replace: true });
    },
    { success: t("recovery.changed") },
  );
  return (
    <Page title={t("recovery.resetTitle")}>
      <Form error={reset.error} onSubmit={(v) => void reset.run(v.new_password ?? "")}>
        <p>{t("recovery.resetText")}</p>
        <NewPassword />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={reset.pending}>
            {t("password.save")}
          </Button>
        </div>
      </Form>
      {reset.error?.code === "invalid_link" && (
        <p>
          <Link to="/forgot-password">{t("recovery.newLink")}</Link>
        </p>
      )}
    </Page>
  );
}
