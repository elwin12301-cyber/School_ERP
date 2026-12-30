import { useTranslation } from "react-i18next";

import { api, send } from "../../../api/client";
import { useAction } from "../../../app/actions";
import { useRestartSession } from "../../../app/session";
import { Button, Form, Page } from "../../../components";
import { NewPassword } from "../NewPassword";

export function ChangeTemporaryPassword() {
  const { t } = useTranslation();
  const restart = useRestartSession();
  const change = useAction(async (new_password: string) => {
    await send(api.PUT("/me/password", { body: { new_password } }));
    await restart();
  });
  return (
    <Page title={t("recovery.temporaryTitle")}>
      <Form error={change.error} onSubmit={(v) => void change.run(v.new_password ?? "")}>
        <p>{t("recovery.temporaryText")}</p>
        <NewPassword />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={change.pending}>
            {t("password.save")}
          </Button>
        </div>
      </Form>
    </Page>
  );
}
