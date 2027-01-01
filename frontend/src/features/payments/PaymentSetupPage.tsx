import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type PaymentSetup, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  ChangedNotice,
  CheckField,
  Copyable,
  Details,
  Form,
  LinkButton,
  Loading,
  Notice,
  Page,
  Section,
  SelectField,
  TextField,
} from "../../components";
import { Loaded, useSeenVersion } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { inRupees, MoneyField, toPaise } from "../fees/data";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { PAYMENTS, usePayments } from "./data";

/** The school's own account with a payment provider (Story 5). */
export function PaymentSetupPage() {
  const { t } = useTranslation();
  const found = useStudentSchools("payment.view");
  const id = found.school?.id ?? "";
  const query = usePayments(
    ["setup", id],
    () => send(api.GET("/schools/{school_id}/payment-setup", { params: { path: { school_id: id } } })),
    id !== "",
  );
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page title={t("onlinePay.setup.title")} actions={<LinkButton to={`/fees/online?school=${id}`}>{t("onlinePay.back")}</LinkButton>}>
      <SchoolChoice found={found} />
      <Loaded query={query}>{(now) => <Setup key={now.school_id} now={now} />}</Loaded>
    </Page>
  );
}

function Setup({ now }: { now: PaymentSetup }) {
  const { t } = useTranslation();
  const dates = useDates();
  const { can } = usePermissions();
  const may = can("payment.settings", now.school_id);
  const [changing, setChanging] = useState(false);
  return (
    <>
      <Section title={t("onlinePay.setup.account")}>
        {now.status === "none" ? (
          <Notice>{t("onlinePay.setup.none")}</Notice>
        ) : (
          <>
            {now.status === "unchecked" && <Notice kind="error">{t("onlinePay.setup.broken")}</Notice>}
            {now.test && <Notice>{t("onlinePay.setup.test")}</Notice>}
            <Details
              items={[
                [t("onlinePay.setup.provider"), now.provider ? t(`onlinePay.providers.${now.provider}`) : ""],
                [t("onlinePay.setup.key"), t("onlinePay.setup.ending", { text: now.key_ending })],
                [t("onlinePay.setup.checked"), now.checked_at ? dates.long(now.checked_at) : ""],
                [t("onlinePay.setup.lastMessage"), now.last_message_at ? dates.long(now.last_message_at) : t("onlinePay.setup.noMessage")],
              ]}
            />
            <p>{t("onlinePay.setup.address")}</p>
            <Copyable label={t("onlinePay.setup.addressLabel")} value={now.message_address ?? ""} />
          </>
        )}
        {may && (changing || now.status === "none") && <Account now={now} onDone={() => setChanging(false)} />}
        {may && !changing && now.status !== "none" && (
          <div className="actions">
            <Button onPress={() => setChanging(true)}>{t("onlinePay.setup.change")}</Button>
          </div>
        )}
      </Section>
      {now.status !== "none" && <Choices now={now} may={may} />}
    </>
  );
}

function Account({ now, onDone }: { now: PaymentSetup; onDone: () => void }) {
  const { t } = useTranslation();
  const [provider, setProvider] = useState<PaymentSetup["providers"][number]>(now.provider ?? "razorpay");
  const save = useAction(
    (v: Record<string, string>, version: number) =>
      send(
        api.PUT("/schools/{school_id}/payment-account", {
          params: { path: { school_id: now.school_id } },
          body: {
            version,
            provider,
            key_id: (v.key_id ?? "").trim(),
            key_secret: (v.key_secret ?? "").trim(),
            message_secret: (v.message_secret ?? "").trim(),
          },
        }),
      ),
    { refresh: [PAYMENTS], success: t("onlinePay.setup.connected"), onDone },
  );
  const version = useSeenVersion(now.version, save.error);
  return (
    <Form label={t("onlinePay.setup.account")} error={save.error} onSubmit={(v) => void save.run(v, version)}>
      <p className="hint">{t(`onlinePay.setup.where.${provider}`)}</p>
      {now.providers.length > 1 && (
        <SelectField
          label={t("onlinePay.setup.provider")}
          value={provider}
          onChange={(e) => setProvider(e.target.value as typeof provider)}
          options={now.providers.map((p) => ({ value: p, label: t(`onlinePay.providers.${p}`) }))}
        />
      )}
      <TextField name="key_id" label={t("onlinePay.setup.keyId")} isRequired maxLength={200} autoComplete="off" />
      <TextField name="key_secret" type="password" label={t("onlinePay.setup.secret")} hint={t("onlinePay.setup.never")} isRequired maxLength={200} autoComplete="off" />
      <TextField name="message_secret" type="password" label={t("onlinePay.setup.messageSecret")} hint={t("onlinePay.setup.messageHint")} isRequired maxLength={200} autoComplete="off" />
      <div className="actions">
        <Button type="submit" kind="primary" isPending={save.pending}>
          {t("onlinePay.setup.connect")}
        </Button>
        {now.status !== "none" && <Button onPress={onDone}>{t("common.cancel")}</Button>}
      </div>
    </Form>
  );
}

function Choices({ now, may }: { now: PaymentSetup; may: boolean }) {
  const { t } = useTranslation();
  const [online, setOnline] = useState(now.online);
  const [part, setPart] = useState(now.part_payments);
  const save = useAction(
    (v: Record<string, string>, version: number) =>
      send(
        api.PATCH("/schools/{school_id}/payment-settings", {
          params: { path: { school_id: now.school_id } },
          body: { version, online, part_payments: part, ...(part ? { lowest_amount: toPaise(v.lowest_amount) } : {}) },
        }),
      ),
    { refresh: [PAYMENTS], success: t("onlinePay.setup.saved") },
  );
  const version = useSeenVersion(now.version, save.error);
  const state = t(now.online ? "onlinePay.setup.on" : "onlinePay.setup.off");
  return (
    <Section title={t("onlinePay.setup.families")}>
      <p>{state}</p>
      {may && (
        <>
          <ChangedNotice error={save.error} refresh={PAYMENTS} items={[[t("onlinePay.setup.families"), state]]} />
          <Form label={t("onlinePay.setup.families")} error={save.error} onSubmit={(v) => void save.run(v, version)}>
            <CheckField label={t("onlinePay.setup.online")} hint={t("onlinePay.setup.onlineHint")} isSelected={online} onChange={setOnline} />
            <CheckField label={t("onlinePay.setup.part")} isSelected={part} onChange={setPart} />
            {part && <MoneyField name="lowest_amount" label={t("onlinePay.setup.lowest")} hint={t("fees.amountHint")} defaultValue={inRupees(now.lowest_amount)} isRequired />}
            <div className="actions">
              <Button type="submit" kind="primary" isPending={save.pending}>
                {t("onlinePay.setup.save")}
              </Button>
            </div>
          </Form>
        </>
      )}
    </Section>
  );
}
