import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router";

import { api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useOrganizationContext, useRestartSession } from "../../app/session";
import { Button, Form, Page } from "../../components";
import { GoogleButton } from "./GoogleButton";
import { NewPassword } from "./NewPassword";

export const tokenFrom = (hash: string) => new URLSearchParams(hash.slice(1)).get("token") ?? "";

export function AcceptInvitation() {
  const { t } = useTranslation();
  const token = tokenFrom(useLocation().hash);
  const organization = useOrganizationContext().data;
  const navigate = useNavigate();
  const restart = useRestartSession();
  const accept = useAction(async (new_password: string) => {
    await send(api.POST("/auth/invitations/accept", { body: { token, new_password } }));
    await restart();
    await navigate("/", { replace: true });
  });
  return (
    <Page title={t("invitation.title", { organization: organization?.name })}>
      <p>{t("invitation.text")}</p>
      <Form error={accept.error} onSubmit={(v) => void accept.run(v.new_password ?? "")}>
        <NewPassword />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={accept.pending}>
            {t("invitation.action")}
          </Button>
        </div>
      </Form>
      {organization?.google_enabled && (
        <GoogleButton purpose="accept_invitation" token={token} label={t("google.accept")} />
      )}
    </Page>
  );
}
