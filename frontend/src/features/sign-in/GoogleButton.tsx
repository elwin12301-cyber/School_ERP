import { useTranslation } from "react-i18next";

import { api, send } from "../../api/client";
import { useAction, useErrorText } from "../../app/actions";
import { Button, Notice } from "../../components";

type Purpose = "sign_in" | "link" | "reauthenticate" | "accept_invitation";
const RETURN_KEY = "google-return";

/** Where to go after Google sends the person back. */
export function takeReturnPath(): string {
  const path = sessionStorage.getItem(RETURN_KEY) ?? "/";
  sessionStorage.removeItem(RETURN_KEY);
  // Only paths of this application, never another site.
  return path.startsWith("/") && !path.startsWith("//") ? path : "/";
}

export function GoogleButton({ purpose, label, token }: { purpose: Purpose; label: string; token?: string }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const start = useAction(async () => {
    const body = { purpose, ...(token ? { invitation_token: token } : {}) };
    const { authorization_url } = await send(api.POST("/auth/google/start", { body }));
    const signedIn = purpose === "link" || purpose === "reauthenticate";
    sessionStorage.setItem(RETURN_KEY, signedIn ? window.location.pathname : "/");
    window.location.assign(authorization_url);
  });
  return (
    <div className="form">
      {start.error && <Notice kind="error">{errorText(start.error)}</Notice>}
      <div>
        <Button isPending={start.pending} onPress={() => void start.run()}>
          {label}
        </Button>
      </div>
      {purpose === "sign_in" && <p className="hint">{t("google.firstTime")}</p>}
    </div>
  );
}
