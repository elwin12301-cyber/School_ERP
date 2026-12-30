import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send, type User } from "../../api/client";
import { useAction } from "../../app/actions";
import { useMe } from "../../app/session";
import { Button, Form, LinkButton, Page, TextField } from "../../components";
import { useSchools } from "../schools/useSchools";
import { AssignmentFields, chosenAssignment } from "./AssignmentFields";
import { TemporaryPassword } from "./TemporaryPassword";

type Added = { user: User; temporary_password: string | null };

export function InvitePage() {
  const { t } = useTranslation();
  const me = useMe();
  const schools = useSchools().data ?? [];
  const key = useRef(crypto.randomUUID());
  const [added, setAdded] = useState<Added | null>(null);
  const add = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/users", {
          params: { header: { "Idempotency-Key": key.current } },
          body: {
            full_name: v.full_name ?? "",
            username: v.username ?? "",
            ...(v.email ? { email: v.email.trim() } : {}),
            assignments: [chosenAssignment(v, me, schools)],
          },
        }),
      ),
    {
      refresh: ["users"],
      onDone: (result) => {
        key.current = crypto.randomUUID();
        setAdded(result);
      },
    },
  );
  if (added) {
    return (
      <Page key="added" title={t("users.addedTitle", { name: added.user.full_name })}>
        {added.temporary_password ? (
          <TemporaryPassword username={added.user.username} password={added.temporary_password} />
        ) : (
          <p>
            {added.user.email
              ? t("users.invitedText", { email: added.user.email })
              : t("users.passwordShownBefore")}
          </p>
        )}
        <div className="actions">
          <Button kind="primary" onPress={() => setAdded(null)}>
            {t("users.addAnother")}
          </Button>
          <LinkButton to={`/staff/${added.user.id}`}>{t("users.open")}</LinkButton>
        </div>
      </Page>
    );
  }
  return (
    <Page key="form" title={t("users.add")}>
      <Form error={add.error} onSubmit={(v) => void add.run(v)}>
        <TextField name="full_name" label={t("users.fullName")} isRequired maxLength={200} />
        <TextField name="username" label={t("users.username")} hint={t("users.usernameHint")} isRequired minLength={3} maxLength={64} autoCapitalize="none" />
        <TextField name="email" type="email" label={t("users.email")} hint={t("users.emailHint")} />
        <AssignmentFields prefix="assignments.0." />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={add.pending}>
            {t("users.add")}
          </Button>
          <LinkButton to="/staff">{t("common.cancel")}</LinkButton>
        </div>
      </Form>
    </Page>
  );
}
