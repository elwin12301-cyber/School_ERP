import { useTranslation } from "react-i18next";

import { api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useSession } from "../../app/session";
import { Button, Dialog, Form, TextField } from "../../components";
import { GoogleButton } from "../sign-in/GoogleButton";

export function ConfirmIdentity({ onClose }: { onClose: (confirmed: boolean) => void }) {
  const { t } = useTranslation();
  const session = useSession().data;
  const me = session?.kind === "signed_in" ? session.me : null;
  const confirm = useAction(
    (password: string, code: string) =>
      send(api.POST("/me/reauthenticate", { body: { password, ...(code ? { code } : {}) } })),
    { onDone: () => onClose(true) },
  );
  return (
    <Dialog title={t("confirm.title")} onClose={() => onClose(false)}>
      <p>{t("confirm.text")}</p>
      {me?.has_password === false ? (
        <GoogleButton purpose="reauthenticate" label={t("confirm.google")} />
      ) : (
        <Form
          error={confirm.error}
          onSubmit={(v) => void confirm.run(v.password ?? "", (v.code ?? "").trim())}
        >
          <TextField
            name="password"
            type="password"
            label={t("signIn.password")}
            autoComplete="current-password"
            isRequired
            autoFocus
          />
          {me?.mfa_enabled && (
            <TextField
              name="code"
              label={t("mfa.code")}
              autoComplete="one-time-code"
              isRequired
              minLength={6}
              maxLength={32}
            />
          )}
          <div className="actions">
            <Button type="submit" kind="primary" isPending={confirm.pending}>
              {t("confirm.action")}
            </Button>
            <Button onPress={() => onClose(false)}>{t("common.cancel")}</Button>
          </div>
        </Form>
      )}
    </Dialog>
  );
}
