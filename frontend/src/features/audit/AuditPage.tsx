import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router";

import { api, type AuditEvent, send } from "../../api/client";
import { useDates } from "../../app/dates";
import { Button, Page, SelectField, Status, Table, TextField, usePages } from "../../components";
import { ACTIONS, PLATFORM_ACTIONS } from "./actions";

type Filters = { action?: string; from?: string; to?: string; actor_id?: string; target_id?: string };
type Focus = { kind: "actor_id" | "target_id"; id: string; label: string } | null;

/** Dates are whole days in the reader's own time zone. */
function dayStart(value: string, addDays = 0): string | undefined {
  if (!value) return undefined;
  const [year = 0, month = 1, day = 1] = value.split("-").map(Number);
  return new Date(year, month - 1, day + addDays).toISOString();
}

export function AuditPage({ platform = false }: { platform?: boolean }) {
  const { t } = useTranslation();
  const dates = useDates();
  const [filters, setFilters] = useState<Filters>({});
  const about = useSearchParams()[0].get("about");
  const [focus, setFocus] = useState<Focus>(
    about ? { kind: "target_id", id: about, label: t("audit.oneStudent") } : null,
  );
  const query = { ...filters, ...(focus ? { [focus.kind]: focus.id } : {}) };
  const pages = usePages(["audit", platform, query], (cursor) => {
    const options = { params: { query: { ...query, cursor } } };
    return send(platform ? api.GET("/platform/audit-events", options) : api.GET("/audit-events", options));
  });
  const name = (action: string) => t(`audit.actions.${action.replace(".", "_")}`, { defaultValue: action });
  const known = (platform ? PLATFORM_ACTIONS : ACTIONS)
    .map((a) => ({ value: a, label: name(a) }))
    .sort((a, b) => a.label.localeCompare(b.label));
  return (
    <Page title={t(platform ? "audit.platformTitle" : "audit.title")}>
      <form
        role="search"
        className="filters"
        onSubmit={(event) => {
          event.preventDefault();
          const data = new FormData(event.currentTarget);
          setFilters({
            action: (data.get("action") as string) || undefined,
            from: dayStart(data.get("from") as string),
            to: dayStart(data.get("to") as string, 1),
          });
        }}
      >
        <SelectField name="action" label={t("audit.action")} options={[{ value: "", label: t("common.any") }, ...known]} />
        <TextField name="from" type="date" label={t("audit.from")} />
        <TextField name="to" type="date" label={t("audit.to")} />
        <Button type="submit">{t("common.search")}</Button>
      </form>
      {focus && (
        <div className="actions">
          <p>{t(focus.kind === "actor_id" ? "audit.onlyBy" : "audit.onlyAbout", { name: focus.label })}</p>
          <Button onPress={() => setFocus(null)}>{t("audit.showAll")}</Button>
        </div>
      )}
      <Table
        label={t("audit.title")}
        pages={pages}
        rowKey={(e) => e.id}
        empty={t("audit.none")}
        columns={[
          { title: t("audit.when"), cell: (e) => dates.long(e.occurred_at) },
          {
            title: t("audit.who"),
            cell: (e) =>
              e.actor_id ? (
                <Button kind="quiet" aria-label={t("audit.showBy", { name: e.actor_label })} onPress={() => setFocus({ kind: "actor_id", id: e.actor_id ?? "", label: e.actor_label })}>
                  {e.actor_label}
                </Button>
              ) : (
                e.actor_label
              ),
          },
          { title: t("audit.what"), cell: (e) => <What event={e} title={name(e.action)} onFocus={setFocus} /> },
          { title: t("audit.result"), cell: (e) => <Status value={e.result} /> },
        ]}
      />
    </Page>
  );
}

function What({ event, title, onFocus }: { event: AuditEvent; title: string; onFocus: (f: Focus) => void }) {
  const { t } = useTranslation();
  const old = event.old_values ?? {};
  const now = event.new_values ?? {};
  const names = [...new Set(["person", ...Object.keys(old), ...Object.keys(now)])]
    .filter((n) => n in old || n in now)
   .filter((n) => !n.endsWith("_id"));
  const text = (value: unknown) => {
    if (value === undefined || value === null || value === "") return t("audit.empty");
    return Array.isArray(value) ? value.join(", ") || t("audit.empty") : String(value);
  };
  return (
    <>
      <strong>{title}</strong>
      {names.map((n) => (
        <div key={n} className="hint">
          {t(`audit.fields.${n}`, { defaultValue: n })}:{" "}
          {n in old && n in now ? t("audit.change", { from: text(old[n]), to: text(now[n]) }) : text(now[n] ?? old[n])}
        </div>
      ))}
      {event.hidden_fields.length > 0 && (
        <div className="hint">
          {t("audit.hidden", { names: event.hidden_fields.map((n) => t(`audit.fields.${n}`, { defaultValue: n })).join(", ") })}
        </div>
      )}
      {event.target_id && (
        <Button kind="quiet" aria-label={t("audit.showAbout", { name: title })} onPress={() => onFocus({ kind: "target_id", id: event.target_id ?? "", label: title })}>
          {t("audit.sameItem")}
        </Button>
      )}
    </>
  );
}
