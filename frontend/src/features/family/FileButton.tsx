import { useTranslation } from "react-i18next";

import { useAction } from "../../app/actions";
import { Button, Notice } from "../../components";
import { saveFile } from "../students/data";

type Props = { load: () => Promise<unknown>; name: string };

/** Saves a file made by the server. If that fails, the reason stays beside the button. */
export function FileButton({ load, name }: Props) {
  const { t } = useTranslation();
  const save = useAction(async () => saveFile((await load()) as Blob, name), { success: t("family.fileSaved") });
  return (
    <>
      <Button kind="primary" isPending={save.pending} onPress={() => void save.run()}>
        {t("family.file")}
      </Button>
      {save.error && <Notice kind="error">{t("family.fileFailed")}</Notice>}
    </>
  );
}
