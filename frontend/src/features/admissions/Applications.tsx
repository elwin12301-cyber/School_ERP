import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";

import { type ApplicationLine, api, send } from "../../api/client";
import { usePermissions } from "../../app/permissions";
import { Button, LinkButton, Loading, Notice, Page, SelectField, Status, Table, TextField, usePages } from "../../components";
import { Loaded } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { ADMISSIONS, useRounds, useSettings } from "./data";

export const STATES = ["received", "waiting_list", "offered", "accepted", "admitted", "not_selected", "withdrawn"] as const;

export function Applications() {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const found = useStudentSchools("admission.view");
  const school = found.school;
  const settings = useSettings(school?.id);
  if (found.query.isPending) return <Loading />;
  if (!school) return <NotFound />;
  const enabled = settings.data?.enabled ?? false;
  const enters = enabled && school.status === "active" && found.campuses.some((c) => can("admission.handle", school.id, c.id));
  return (
    <Page
      title={t("admissions.title")}
      actions={
        <>
          <LinkButton to={`/applications/places?school=${school.id}`}>{t("admissions.places.link")}</LinkButton>
          {enabled && <LinkButton to={`/applications/overview?school=${school.id}`}>{t("admissions.overview.title")}</LinkButton>}
          {enabled && <LinkButton to={`/applications/enquiries?school=${school.id}`}>{t("admissions.enquiries.title")}</LinkButton>}
          <LinkButton to={`/applications/setup?school=${school.id}`}>{t("admissions.setupLink")}</LinkButton>
          {enters && (
            <LinkButton kind="primary" to={`/applications/new?school=${school.id}`}>
              {t("admissions.list.enter")}
            </LinkButton>
          )}
        </>
      }
    >
      <SchoolChoice found={found} />
      <Loaded query={settings}>
        {(now) =>
          now.enabled ? (
            <>
              <p>
                {t("admissions.list.publicAddress")} <a href="/admissions">{`${window.location.origin}/admissions`}</a>
              </p>
              <List key={school.id} schoolId={school.id} />
            </>
          ) : (
            <Notice>{t("admissions.offNoRight")}</Notice>
          )
        }
      </Loaded>
    </Page>
  );
}

function List({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const rounds = useRounds(schoolId);
  const [params, setParams] = useSearchParams();
  const [text, setText] = useState(params.get("q") ?? "");
  const value = (name: string) => params.get(name) ?? "";
  const set = (name: string, next: string) => {
    const all = new URLSearchParams(params);
    if (next) all.set(name, next);
    else all.delete(name);
    setParams(all, { replace: true });
  };
  const query = {
    round_id: value("round") || undefined,
    state: (value("state") || undefined) as (typeof STATES)[number] | undefined,
    missing: value("missing") ? value("missing") === "yes" : undefined,
    q: value("q") || undefined,
    // Set by the links of the overview.
    round_class_id: value("class") || undefined,
    holding: value("holding") ? true : undefined,
  };
  const pages = usePages<ApplicationLine>([ADMISSIONS, "list", schoolId, query], (cursor) =>
    send(api.GET("/admissions/schools/{school_id}/applications", { params: { path: { school_id: schoolId }, query: { ...query, cursor } } })),
  );
  const all = [{ value: "", label: t("admissions.list.all") }];
  return (
    <>
      <form
        className="filters"
        role="search"
        onSubmit={(e) => {
          e.preventDefault();
          set("q", text.trim());
        }}
      >
        <SelectField
          label={t("admissions.list.round")}
          value={value("round")}
          onChange={(e) => set("round", e.target.value)}
          options={[...all, ...(rounds.data ?? []).map((r) => ({ value: r.id, label: r.name }))]}
        />
        <SelectField
          label={t("admissions.list.state")}
          value={value("state")}
          onChange={(e) => set("state", e.target.value)}
          options={[...all, ...STATES.map((s) => ({ value: s, label: t(`status.${s}`) }))]}
        />
        <SelectField
          label={t("admissions.list.documents")}
          value={value("missing")}
          onChange={(e) => set("missing", e.target.value)}
          options={[...all, { value: "yes", label: t("admissions.list.missingOnly") }, { value: "no", label: t("admissions.list.completeOnly") }]}
        />
        <TextField type="search" label={t("admissions.list.search")} value={text} onChange={setText} maxLength={200} />
        <Button type="submit">{t("admissions.list.find")}</Button>
      </form>
      {(value("class") || value("holding")) && (
        <div>
          <Button onPress={() => setParams({ school: schoolId }, { replace: true })}>{t("admissions.list.showAll")}</Button>
        </div>
      )}
      <Table
        label={t("admissions.list.title")}
        pages={pages}
        rowKey={(r) => r.id}
        empty={t("admissions.list.none")}
        columns={[
          // Only the number is left of an application whose details were deleted.
          { title: t("admissions.list.number"), cell: (r) => (r.full_name ? <Link to={`/applications/${r.id}`}>{r.number}</Link> : r.number) },
          { title: t("apply.child.full_name"), cell: (r) => r.full_name || t("admissions.list.deleted") },
          { title: t("apply.class"), cell: (r) => r.class_name },
          { title: t("admissions.list.state"), cell: (r) => <Status value={r.state} /> },
          {
            title: t("admissions.list.toDo"),
            cell: (r) =>
              [
                r.missing ? t("admissions.list.missingCount", { count: r.missing }) : null,
                r.unmet ? t("admissions.list.unmetCount", { count: r.unmet }) : null,
                r.checked ? null : t("admissions.list.unchecked"),
              ]
                .filter(Boolean)
                .join(", "),
          },
        ]}
      />
    </>
  );
}
