import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";

import { api, type LetterFound, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useOrganizationContext, useRestartSession } from "../../app/session";
import { Button, Form, Notice, Page, TextField } from "../../components";

type Typed = { code: string; phone_digits: string };

/** Opens an account with the printed letter: first the code, then a password (Story 1). */
export function LetterPage() {
  const { t } = useTranslation();
  const organization = useOrganizationContext().data;
  const [typed, setTyped] = useState<Typed | null>(null);
  const [found, setFound] = useState<LetterFound | null>(null);
  const check = useAction((body: Typed) => send(api.POST("/portal-letters/check", { body })), { onDone: setFound });
  if (found && typed) return <ChoosePassword typed={typed} found={found} />;
  return (
    <Page title={t("letter.title")}>
      <p className="entry-lead">{t("letter.text", { organization: organization?.name })}</p>
      <Form
        error={check.error}
        onSubmit={(v) => {
          const body = { code: (v.code ?? "").trim(), phone_digits: (v.phone_digits ?? "").trim() };
          setTyped(body);
          void check.run(body);
        }}
      >
        <TextField
          name="code"
          label={t("letter.code")}
          hint={t("letter.codeHint")}
          autoComplete="off"
          autoCapitalize="none"
          spellCheck="false"
          isRequired
          minLength={12}
          maxLength={20}
        />
        <TextField
          name="phone_digits"
          label={t("letter.digits")}
          hint={t("letter.digitsHint")}
          inputMode="numeric"
          autoComplete="off"
          isRequired
          pattern="[0-9]{4}"
          maxLength={4}
        />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={check.pending}>
            {t("common.continue")}
          </Button>
        </div>
      </Form>
      <p>
        <Link to="/">{t("letter.signIn")}</Link>
      </p>
    </Page>
  );
}

function ChoosePassword({ typed, found }: { typed: Typed; found: LetterFound }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const restart = useRestartSession();
  const use = useAction(async (username: string, password: string) => {
    await send(api.POST("/portal-letters/use", { body: { ...typed, username, password } }));
    await restart();
    await navigate("/", { replace: true });
  });
  return (
    <Page title={t("letter.hello", { name: found.guardian_name })}>
      {found.has_password && <Notice>{t("letter.replaces")}</Notice>}
      <Form error={use.error} onSubmit={(v) => void use.run((v.username ?? "").trim(), v.password ?? "")}>
        <TextField
          name="username"
          label={t("letter.username")}
          hint={t("letter.usernameHint")}
          defaultValue={found.username}
          autoComplete="username"
          autoCapitalize="none"
          spellCheck="false"
          isRequired
          minLength={3}
          maxLength={60}
        />
        <TextField
          name="password"
          type="password"
          label={t("password.new")}
          hint={t("password.rule")}
          autoComplete="new-password"
          isRequired
          minLength={12}
          maxLength={128}
        />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={use.pending}>
            {t("letter.action")}
          </Button>
        </div>
      </Form>
    </Page>
  );
}
