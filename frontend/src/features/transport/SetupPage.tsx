import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send, type TransportSettings } from "../../api/client";
import { useAction } from "../../app/actions";
import { usePermissions } from "../../app/permissions";
import { Button, CheckField, EmptyState, Form, Section, SelectField, TextField } from "../../components";
import { Loaded, usualYear, useYears } from "../academics/data";
import { inRupees, toPaise, useMoney } from "../fees/data";
import { SchoolPage, TRANSPORT, useTransport } from "./data";

/** Turning transport on, the amount of each stop, and charges that do not match (story 3). */
export function TransportSetupPage() {
  const { canAnywhere } = usePermissions();
  const manage = canAnywhere("transport.manage");
  return (
    <SchoolPage title="transport.setup.title" code={manage ? "transport.manage" : "transport.fees"}>
      {(_, schoolId) => <Setup schoolId={schoolId} manage={manage} />}
    </SchoolPage>
  );
}

function Setup({ schoolId, manage }: { schoolId: string; manage: boolean }) {
  const { can } = usePermissions();
  const path = { school_id: schoolId };
  const settings = useTransport(
    ["settings", schoolId],
    () => send(api.GET("/transport/schools/{school_id}/settings", { params: { path } })),
    manage && can("transport.manage", schoolId),
  );
  const fees = can("transport.fees", schoolId);
  return (
    <>
      {settings.data && <General key={settings.data.version} schoolId={schoolId} now={settings.data} />}
      {fees && <Amounts schoolId={schoolId} />}
      {fees && <Mismatches schoolId={schoolId} />}
    </>
  );
}

function General({ schoolId, now }: { schoolId: string; now: TransportSettings }) {
  const { t } = useTranslation();
  const [enabled, setEnabled] = useState(now.enabled);
  const [head, setHead] = useState(now.fee_head_id ?? "");
  const [provider, setProvider] = useState(now.provider ?? "");
  const heads = useTransport(["heads", schoolId], () =>
    send(api.GET("/schools/{school_id}/fee-heads", { params: { path: { school_id: schoolId } } })),
  );
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.PUT("/transport/schools/{school_id}/settings", {
          params: { path: { school_id: schoolId } },
          body: {
            enabled,
            fee_head_id: head || null,
            one_way_percent: Number(v.one_way_percent),
            warning_days: Number(v.warning_days),
            provider: provider || null,
            key_id: provider ? v.key_id || null : null,
            secret: provider ? v.secret || null : null,
            version: now.version,
          },
        }),
      ),
    { refresh: [TRANSPORT], success: t("transport.saved") },
  );
  const optional = (heads.data ?? []).filter((h) => h.applies_to === "optional" && h.status === "active");
  return (
    <Section title={t("transport.setup.general")}>
      <Form label={t("transport.setup.general")} error={save.error} onSubmit={(v) => void save.run(v)}>
        <CheckField label={t("transport.setup.enabled")} isSelected={enabled} onChange={setEnabled} />
        <SelectField
          label={t("transport.setup.head")}
          hint={t("transport.setup.headHint")}
          name="fee_head_id"
          value={head}
          onChange={(e) => setHead(e.target.value)}
          options={[{ value: "", label: t("transport.none") }, ...optional.map((h) => ({ value: h.id, label: h.name }))]}
        />
        <TextField name="one_way_percent" type="number" label={t("transport.setup.oneWay")} defaultValue={String(now.one_way_percent)} isRequired />
        <TextField name="warning_days" type="number" label={t("transport.setup.warning")} defaultValue={String(now.warning_days)} isRequired />
        {now.providers.length > 0 && (
          <>
            <SelectField
              label={t("transport.setup.provider")}
              name="provider"
              value={provider}
              onChange={(e) => setProvider(e.target.value)}
              options={[{ value: "", label: t("transport.none") }, ...now.providers.map((p) => ({ value: p, label: p }))]}
            />
            {provider && (
              <>
                <TextField name="key_id" label={t("transport.setup.key")} defaultValue={now.key_id ?? ""} isRequired maxLength={60} />
                <TextField name="secret" type="password" label={t("transport.setup.secret")} hint={now.key_id ? t("transport.setup.secretKeep") : undefined} maxLength={60} />
              </>
            )}
          </>
        )}
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("common.save")}
          </Button>
        </div>
      </Form>
    </Section>
  );
}

function Amounts({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const years = useYears(schoolId);
  const [chosen, setChosen] = useState("");
  const year = chosen || (usualYear(years.data ?? [])?.id ?? "");
  const amounts = useTransport(
    ["amounts", schoolId, year],
    () => send(api.GET("/transport/schools/{school_id}/amounts", { params: { path: { school_id: schoolId }, query: { year_id: year } } })),
    Boolean(year),
  );
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.PUT("/transport/schools/{school_id}/amounts/{year_id}", {
          params: { path: { school_id: schoolId, year_id: year } },
          body: { items: Object.entries(v).filter(([, text]) => text).map(([stop_id, text]) => ({ stop_id, amount: toPaise(text) ?? -1 })) },
        }),
      ),
    { refresh: [TRANSPORT], success: t("transport.saved") },
  );
  return (
    <Section title={t("transport.amounts.title")}>
      <p className="hint">{t("transport.amounts.hint")}</p>
      <SelectField
        label={t("transport.amounts.year")}
        value={year}
        onChange={(e) => setChosen(e.target.value)}
        options={(years.data ?? []).map((y) => ({ value: y.id, label: y.name }))}
      />
      {year && (
        <Loaded query={amounts}>
          {(found) =>
            found.items.length ? (
              <Form key={year} label={t("transport.amounts.title")} error={save.error} onSubmit={(v) => void save.run(v)}>
                {found.items.map((i) => (
                  <TextField
                    key={i.stop_id}
                    name={i.stop_id}
                    inputMode="decimal"
                    label={t("transport.amounts.for", { route: i.route_name, stop: i.stop_name })}
                    defaultValue={inRupees(i.amount)}
                  />
                ))}
                <Button type="submit" isPending={save.pending}>
                  {t("transport.amounts.save")}
                </Button>
              </Form>
            ) : (
              <EmptyState>{t("transport.amounts.none")}</EmptyState>
            )
          }
        </Loaded>
      )}
    </Section>
  );
}

function Mismatches({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const money = useMoney();
  const path = { school_id: schoolId };
  const found = useTransport(["mismatches", schoolId], () =>
    send(api.GET("/transport/schools/{school_id}/mismatches", { params: { path } })),
  );
  const charge = useAction(
    (ids: string[]) => send(api.POST("/transport/schools/{school_id}/mismatches/charge", { params: { path }, body: { student_ids: ids } })),
    { refresh: [TRANSPORT], success: t("transport.saved") },
  );
  const shown = (amount: number | null) => (amount === null ? t("transport.none") : money(amount));
  return (
    <Section title={t("transport.mismatches.title")}>
      <Loaded query={found}>
        {(list) =>
          list.items.length ? (
            <>
              <ul className="lines">
                {list.items.map((m) => (
                  <li key={`${m.student_id}-${m.instalment}`}>
                    {t("transport.mismatches.line", {
                      name: m.full_name,
                      instalment: m.instalment,
                      charged: shown(m.charged),
                      expected: shown(m.expected),
                    })}
                    {m.waiting_approval && <strong> {t("transport.mismatches.waiting")}</strong>}
                  </li>
                ))}
              </ul>
              {charge.error && <p className="field-error">{charge.error.message}</p>}
              <Button isPending={charge.pending} onPress={() => void charge.run([...new Set(list.items.map((m) => m.student_id))])}>
                {t("transport.mismatches.charge")}
              </Button>
            </>
          ) : (
            <EmptyState>{t("transport.mismatches.none")}</EmptyState>
          )
        }
      </Loaded>
    </Section>
  );
}
