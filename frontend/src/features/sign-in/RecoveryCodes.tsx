import { useTranslation } from "react-i18next";

import { useAnnounce } from "../../app/actions";
import { Button } from "../../components";

export function RecoveryCodes({ codes, onDone }: { codes: string[]; onDone: () => void }) {
  const { t } = useTranslation();
  const announce = useAnnounce();
  const copy = () =>
    void navigator.clipboard.writeText(codes.join("\n")).then(() => announce(t("common.copied")));
  return (
    <div className="form">
      <h2>{t("recoveryCodes.title")}</h2>
      <p>{t("recoveryCodes.text")}</p>
      <ul className="codes" dir="ltr">
        {codes.map((code) => (
          <li key={code}>{code}</li>
        ))}
      </ul>
      <div className="actions">
        <Button kind="primary" onPress={onDone}>
          {t("recoveryCodes.saved")}
        </Button>
        <Button onPress={copy}>{t("recoveryCodes.copy")}</Button>
      </div>
    </div>
  );
}
