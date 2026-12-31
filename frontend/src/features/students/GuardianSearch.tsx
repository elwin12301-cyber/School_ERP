import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type GuardianMatch, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, Dialog, EmptyState, Form, TextField } from "../../components";

type Props = { schoolId?: string; known: GuardianMatch | null; onChoose: (match: GuardianMatch | null) => void };

/** Finds a guardian of another child, so that brothers and sisters share one record. */
export function GuardianSearch({ schoolId, known, onChoose }: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [found, setFound] = useState<GuardianMatch[] | null>(null);
  const search = useAction(
    (text: string) => send(api.POST("/guardians/search", { body: { text, school_id: schoolId } })),
    { onDone: setFound },
  );
  if (known) return <Button onPress={() => onChoose(null)}>{t("students.newGuardian")}</Button>;
  return (
    <>
      <Button onPress={() => setOpen(true)}>{t("students.knownGuardian")}</Button>
      {open && (
        <Dialog title={t("students.knownGuardian")} onClose={() => setOpen(false)}>
          <Form error={search.error} onSubmit={(v) => void search.run(v.guardian ?? "")}>
            <TextField name="guardian" type="search" label={t("students.findGuardian")} isRequired minLength={3} maxLength={100} autoFocus />
            <div className="actions">
              <Button type="submit" kind="primary" isPending={search.pending}>
                {t("common.search")}
              </Button>
              <Button onPress={() => setOpen(false)}>{t("common.cancel")}</Button>
            </div>
          </Form>
          {found?.length === 0 && <EmptyState>{t("students.noGuardian")}</EmptyState>}
          <ul className="plain">
            {found?.map((match) => (
              <li key={match.guardian.id}>
                <span>
                  {match.guardian.full_name} <span dir="ltr">{match.guardian.phone}</span>
                  <span className="hint">
                    {t("students.childrenAre", { children: match.students.map((s) => s.full_name).join(", ") })}
                  </span>
                </span>
                <Button
                  aria-label={t("students.useNamed", { name: match.guardian.full_name })}
                  onPress={() => {
                    onChoose(match);
                    setOpen(false);
                  }}
                >
                  {t("students.use")}
                </Button>
              </li>
            ))}
          </ul>
        </Dialog>
      )}
    </>
  );
}
