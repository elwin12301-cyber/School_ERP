import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router";

import { api, send } from "../../api/client";
import { useAction, useErrorText } from "../../app/actions";
import { useRestartSession } from "../../app/session";
import { LinkButton, Loading, Notice, Page } from "../../components";
import { takeReturnPath } from "./GoogleButton";

export function GoogleReturn() {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const navigate = useNavigate();
  const restart = useRestartSession();
  const values = new URLSearchParams(useLocation().hash.slice(1));
  const code = values.get("code");
  const started = useRef(false);
  const complete = useAction(async (handoff: string) => {
    await send(api.POST("/auth/google/complete", { body: { code: handoff } }));
    await restart();
    await navigate(takeReturnPath(), { replace: true });
  });
  useEffect(() => {
    if (!code || started.current) return;
    started.current = true; // the code works once
    void complete.run(code);
  });
  if (code && !complete.error) return <Loading />;
  const cancelled = values.get("error") === "cancelled";
  return (
    <Page title={t(cancelled ? "google.cancelledTitle" : "google.failedTitle")}>
      {!cancelled && (
        <Notice kind="error">
          {complete.error ? errorText(complete.error) : t("google.failedText")}
        </Notice>
      )}
      {cancelled && <p>{t("google.cancelledText")}</p>}
      <div>
        <LinkButton to="/" kind="primary">
          {t("common.continue")}
        </LinkButton>
      </div>
    </Page>
  );
}
