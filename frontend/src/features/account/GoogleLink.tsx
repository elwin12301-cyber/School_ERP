import { useTranslation } from "react-i18next";

import { api, send } from "../../api/client";
import { useAction, useErrorText } from "../../app/actions";
import { useMe } from "../../app/session";
import { Button, Notice, Section } from "../../components";
import { GoogleButton } from "../sign-in/GoogleButton";

export function GoogleLink() {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const me = useMe();
  const unlink = useAction(() => send(api.DELETE("/me/google")), {
    refresh: ["session"],
    success: t("google.unlinked"),
  });
  return (
    <Section title={t("google.title")}>
      <p>{t(me.google_linked ? "google.linked" : "google.notLinked")}</p>
      {unlink.error && <Notice kind="error">{errorText(unlink.error)}</Notice>}
      {me.google_linked ? (
        <div>
          <Button isPending={unlink.pending} onPress={() => void unlink.run()}>
            {t("google.unlink")}
          </Button>
        </div>
      ) : (
        <GoogleButton purpose="link" label={t("google.link")} />
      )}
    </Section>
  );
}
