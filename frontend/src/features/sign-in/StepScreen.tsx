import { useTranslation } from "react-i18next";

import { api, send, type Step } from "../../api/client";
import { useAction } from "../../app/actions";
import { useRestartSession } from "../../app/session";
import { Button, Page } from "../../components";
import { MfaSetup } from "./MfaSetup";
import { ChangeTemporaryPassword } from "./recovery/ChangeTemporaryPassword";
import { VerifyCode } from "./VerifyCode";

/** Steps the server requires before the rest of the application opens. */
export function StepScreen({ step }: { step: Step }) {
  const { t } = useTranslation();
  const restart = useRestartSession();
  const leave = useAction(() => send(api.POST("/auth/sign-out")), { onDone: () => void restart() });
  return (
    <>
      {step === "verify_mfa" && <VerifyCode />}
      {step === "change_password" && <ChangeTemporaryPassword />}
      {step === "enrol_mfa" && (
        <Page title={t("mfa.requiredTitle")}>
          <p>{t("mfa.requiredText")}</p>
          <MfaSetup onDone={() => void restart()} />
        </Page>
      )}
      <div>
        <Button kind="quiet" onPress={() => void leave.run()}>
          {t("signIn.useAnother")}
        </Button>
      </div>
    </>
  );
}
