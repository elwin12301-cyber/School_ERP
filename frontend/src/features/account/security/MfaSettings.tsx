import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send } from "../../../api/client";
import { useAction, useErrorText } from "../../../app/actions";
import { useMe } from "../../../app/session";
import { Button, Dialog, Notice, Section } from "../../../components";
import { MfaSetup } from "../../sign-in/MfaSetup";
import { RecoveryCodes } from "../../sign-in/RecoveryCodes";

export function MfaSettings() {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const me = useMe();
  const client = useQueryClient();
  const [setup, setSetup] = useState(false);
  const [codes, setCodes] = useState<string[] | null>(null);
  const replace = useAction(() => send(api.POST("/me/mfa/recovery-codes")), {
    onDone: (result) => setCodes(result.codes),
  });
  const disable = useAction(() => send(api.DELETE("/me/mfa")), {
    refresh: ["session"],
    success: t("mfa.turnedOff"),
  });
  const error = replace.error ?? disable.error;
  const finish = () => {
    setSetup(false);
    setCodes(null);
    void client.invalidateQueries({ queryKey: ["session"] });
  };
  return (
    <Section title={t("mfa.title")}>
      <p>{t(me.mfa_enabled ? "mfa.on" : "mfa.off")}</p>
      {me.mfa_required && <p className="muted">{t("mfa.mandatory")}</p>}
      {error && <Notice kind="error">{errorText(error)}</Notice>}
      <div className="actions">
        <Button onPress={() => setSetup(true)}>{t(me.mfa_enabled ? "mfa.replace" : "mfa.start")}</Button>
        {me.mfa_enabled && (
          <Button isPending={replace.pending} onPress={() => void replace.run()}>
            {t("recoveryCodes.replace")}
          </Button>
        )}
        {me.mfa_enabled && !me.mfa_required && (
          <Button isPending={disable.pending} onPress={() => void disable.run()}>
            {t("mfa.turnOff")}
          </Button>
        )}
      </div>
      {(setup || codes) && (
        <Dialog title={t("mfa.title")} onClose={finish} closable={!codes}>
          {codes ? <RecoveryCodes codes={codes} onDone={finish} /> : <MfaSetup onDone={finish} />}
        </Dialog>
      )}
    </Section>
  );
}
