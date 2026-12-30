import { toDataURL } from "qrcode";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send } from "../../api/client";
import { useAction, useErrorText } from "../../app/actions";
import { Button, Copyable, Form, Notice, TextField } from "../../components";
import { RecoveryCodes } from "./RecoveryCodes";

type Setup = { secret: string; picture: string };

/** Setting up an authenticator app, then showing recovery codes once. */
export function MfaSetup({ onDone }: { onDone: () => void }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const [setup, setSetup] = useState<Setup | null>(null);
  const [codes, setCodes] = useState<string[] | null>(null);
  const start = useAction(
    async () => {
      const { secret, otpauth_uri } = await send(api.POST("/me/mfa/enrol"));
      return { secret, picture: await toDataURL(otpauth_uri, { margin: 2, width: 416 }) };
    },
    { onDone: setSetup },
  );
  const confirm = useAction((code: string) => send(api.POST("/me/mfa/confirm", { body: { code } })), {
    onDone: (result) => setCodes(result.codes),
  });

  if (codes) return <RecoveryCodes codes={codes} onDone={onDone} />;
  if (!setup) {
    return (
      <div className="form">
        {start.error && <Notice kind="error">{errorText(start.error)}</Notice>}
        <p>{t("mfa.needApp")}</p>
        <div>
          <Button kind="primary" isPending={start.pending} onPress={() => void start.run()}>
            {t("mfa.start")}
          </Button>
        </div>
      </div>
    );
  }
  return (
    <Form error={confirm.error} onSubmit={(v) => void confirm.run((v.code ?? "").trim())}>
      <p>{t("mfa.scan")}</p>
      <img className="qr" src={setup.picture} alt={t("mfa.qr")} width={208} height={208} />
      <p>{t("mfa.manual")}</p>
      <Copyable value={setup.secret} label={t("mfa.key")} />
      <TextField
        name="code"
        label={t("mfa.appCode")}
        inputMode="numeric"
        autoComplete="one-time-code"
        isRequired
        minLength={6}
        maxLength={6}
      />
      <div className="actions">
        <Button type="submit" kind="primary" isPending={confirm.pending}>
          {t("mfa.turnOn")}
        </Button>
      </div>
    </Form>
  );
}
