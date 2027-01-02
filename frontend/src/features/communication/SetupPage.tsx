import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type MessagingSettings, type NoticeRule, type PhoneAccount, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, CheckField, Form, Loading, Notice, Page, Section, SelectField, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { COMM, useCommData } from "./data";

/** Turning the feature on, quiet hours, automatic notices and phone ways (stories 3 and 5). */
export function CommSetupPage() {
  const { t } = useTranslation();
  const found = useStudentSchools("message.setup");
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page title={t("comm.setup.title")}>
      <SchoolChoice found={found} />
      <School key={found.school.id} schoolId={found.school.id} />
    </Page>
  );
}

function School({ schoolId }: { schoolId: string }) {
  const path = { school_id: schoolId };
  const settings = useCommData(["settings", schoolId], () =>
    send(api.GET("/comm/schools/{school_id}/settings", { params: { path } })),
  );
  return (
    <Loaded query={settings}>
      {(now) => (
        <>
          <General key={now.version} schoolId={schoolId} now={now} />
          {now.enabled && <Rules schoolId={schoolId} />}
          {now.enabled && <Ways schoolId={schoolId} />}
        </>
      )}
    </Loaded>
  );
}

function General({ schoolId, now }: { schoolId: string; now: MessagingSettings }) {
  const { t } = useTranslation();
  const [enabled, setEnabled] = useState(now.enabled);
  const [email, setEmail] = useState(now.email_on);
  const [from, setFrom] = useState(now.quiet_from ?? "");
  const [to, setTo] = useState(now.quiet_to ?? "");
  const save = useAction(
    () =>
      send(
        api.PATCH("/comm/schools/{school_id}/settings", {
          params: { path: { school_id: schoolId } },
          body: { version: now.version, enabled, email_on: email, quiet_from: from || null, quiet_to: to || null },
        }),
      ),
    { refresh: [COMM], success: t("comm.setup.saved") },
  );
  return (
    <Section title={t("comm.setup.general")}>
      <Form label={t("comm.setup.general")} error={save.error} onSubmit={() => void save.run()}>
        <CheckField label={t("comm.setup.enabled")} isSelected={enabled} onChange={setEnabled} />
        <CheckField label={t("comm.setup.email")} isSelected={email} onChange={setEmail} />
        <TextField name="quiet_from" type="time" label={t("comm.setup.quietFrom")} value={from} onChange={setFrom} />
        <TextField name="quiet_to" type="time" label={t("comm.setup.quietTo")} value={to} onChange={setTo} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("common.save")}
          </Button>
        </div>
      </Form>
    </Section>
  );
}

function Rules({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const rules = useCommData(["rules", schoolId], () =>
    send(api.GET("/comm/schools/{school_id}/rules", { params: { path: { school_id: schoolId } } })),
  );
  return (
    <Section title={t("comm.setup.rules")}>
      <p className="hint">{t("comm.setup.rulesHint")}</p>
      <Loaded query={rules}>
        {(found) => (
          <>
            {found.items.map((r) => (
              <Rule key={`${r.event}-${r.version}`} schoolId={schoolId} rule={r} />
            ))}
          </>
        )}
      </Loaded>
    </Section>
  );
}

function Rule({ schoolId, rule }: { schoolId: string; rule: NoticeRule }) {
  const { t } = useTranslation();
  const [on, setOn] = useState(rule.on);
  const [at, setAt] = useState(rule.send_at ?? "");
  const [text, setText] = useState(rule.text ?? "");
  const name = t(`comm.events.${rule.event}`);
  const save = useAction(
    () =>
      send(
        api.PUT("/comm/schools/{school_id}/rules/{event}", {
          params: { path: { school_id: schoolId, event: rule.event } },
          body: { version: rule.version, on, send_at: at || null, text: text || null },
        }),
      ),
    { refresh: [COMM], success: t("comm.setup.saved") },
  );
  return (
    <Form label={name} error={save.error} onSubmit={() => void save.run()}>
      <h3>{name}</h3>
      <CheckField label={t("comm.setup.ruleOn", { name })} isSelected={on} onChange={setOn} />
      <TextField type="time" label={t("comm.setup.sendAt", { name })} value={at} onChange={setAt} />
      <TextField label={t("comm.setup.wording", { name })} hint={t("comm.setup.wordingHint")} value={text} onChange={setText} maxLength={500} />
      <div className="actions">
        <Button type="submit" isPending={save.pending}>
          {t("comm.setup.saveRule", { name })}
        </Button>
      </div>
    </Form>
  );
}

function Ways({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const ways = useCommData(["ways", schoolId], () =>
    send(api.GET("/comm/schools/{school_id}/ways", { params: { path: { school_id: schoolId } } })),
  );
  return (
    <Section title={t("comm.setup.ways")}>
      <Loaded query={ways}>
        {(found) =>
          found.providers.length ? (
            <>
              {found.items.map((w) => (
                <Way key={`${w.way}-${w.version}`} schoolId={schoolId} way={w} providers={found.providers} />
              ))}
            </>
          ) : (
            <Notice>{t("comm.setup.noProvider")}</Notice>
          )
        }
      </Loaded>
    </Section>
  );
}

function Way({ schoolId, way, providers }: { schoolId: string; way: PhoneAccount; providers: string[] }) {
  const { t } = useTranslation();
  const [provider, setProvider] = useState(way.provider ?? providers[0] ?? "");
  const [account, setAccount] = useState(way.key_id ?? "");
  const [secret, setSecret] = useState("");
  const [limit, setLimit] = useState(String(way.monthly_limit ?? 1000));
  const [on, setOn] = useState(way.on);
  const [phone, setPhone] = useState("");
  const name = t(`comm.ways.${way.way}`);
  const path = { school_id: schoolId, way: way.way };
  const save = useAction(
    () =>
      send(
        api.PUT("/comm/schools/{school_id}/ways/{way}", {
          params: { path },
          body: { version: way.version, provider, key_id: account, secret: secret || undefined, monthly_limit: Number(limit), on },
        }),
      ),
    { refresh: [COMM], success: t("comm.setup.saved") },
  );
  const test = useAction(
    () => send(api.POST("/comm/schools/{school_id}/ways/{way}/test", { params: { path }, body: { phone } })),
    { refresh: [COMM] },
  );
  return (
    <>
      <h3>{name}</h3>
      <p className="hint">
        {[way.tested ? t("comm.setup.tested") : t("comm.setup.notTested"), t("comm.setup.sentThisMonth", { count: way.sent_this_month })].join(", ")}
      </p>
      <Form label={name} error={save.error} onSubmit={() => void save.run()}>
        <SelectField
          label={t("comm.setup.provider", { name })}
          value={provider}
          onChange={(e) => setProvider(e.target.value)}
          options={providers.map((p) => ({ value: p, label: p }))}
        />
        <TextField label={t("comm.setup.account", { name })} value={account} onChange={setAccount} isRequired />
        <TextField label={t("comm.setup.secret", { name })} type="password" value={secret} onChange={setSecret} autoComplete="off" />
        <TextField label={t("comm.setup.limit", { name })} inputMode="numeric" value={limit} onChange={setLimit} isRequired />
        <CheckField label={t("comm.setup.useWay", { name })} isSelected={on} onChange={setOn} />
        <div className="actions">
          <Button type="submit" isPending={save.pending}>
            {t("comm.setup.saveWay", { name })}
          </Button>
        </div>
      </Form>
      {way.version > 0 && (
        <Form label={t("comm.setup.test", { name })} error={test.error} onSubmit={() => void test.run()}>
          <TextField label={t("comm.setup.testPhone", { name })} type="tel" value={phone} onChange={setPhone} isRequired />
          <div className="actions">
            <Button type="submit" isPending={test.pending}>
              {t("comm.setup.test", { name })}
            </Button>
          </div>
        </Form>
      )}
    </>
  );
}
