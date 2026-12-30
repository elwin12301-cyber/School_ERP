import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, send, type User } from "../../api/client";
import { usePermissions } from "../../app/permissions";
import { Button, LinkButton, Page, SelectField, Status, Table, TextField, usePages } from "../../components";
import { useSchools } from "../schools/useSchools";
import { usePlaceName } from "./AssignmentList";

type Filters = { q?: string; status?: User["status"]; school_id?: string };

export function UsersPage() {
  const { t } = useTranslation();
  const { canAnywhere } = usePermissions();
  const schools = useSchools().data ?? [];
  const place = usePlaceName();
  const [filters, setFilters] = useState<Filters>({});
  const pages = usePages(["users", filters], (cursor) =>
    send(api.GET("/users", { params: { query: { ...filters, cursor } } })),
  );
  const add = canAnywhere("user.invite") && (
    <LinkButton to="/staff/new" kind="primary">
      {t("users.add")}
    </LinkButton>
  );
  return (
    <Page title={t("users.title")} actions={add}>
      <form
        role="search"
        className="filters"
        onSubmit={(event) => {
          event.preventDefault();
          const data = new FormData(event.currentTarget);
          const value = (name: string) => (data.get(name) as string).trim() || undefined;
          setFilters({
            q: value("q"),
            status: value("status") as Filters["status"],
            school_id: value("school_id"),
          });
        }}
      >
        <TextField name="q" type="search" label={t("users.search")} />
        <SelectField
          name="status"
          label={t("users.status")}
          options={[
            { value: "", label: t("common.any") },
            ...["active", "invited", "inactive"].map((s) => ({ value: s, label: t(`status.${s}`) })),
          ]}
        />
        <SelectField
          name="school_id"
          label={t("users.school")}
          options={[{ value: "", label: t("common.any") }, ...schools.map((s) => ({ value: s.id, label: s.name }))]}
        />
        <Button type="submit">{t("common.search")}</Button>
      </form>
      <Table
        label={t("users.title")}
        pages={pages}
        rowKey={(u) => u.id}
        empty={t(Object.values(filters).some(Boolean) ? "users.noMatch" : "users.none")}
        columns={[
          { title: t("users.name"), cell: (u) => <Link to={`/staff/${u.id}`}>{u.full_name}</Link> },
          { title: t("users.username"), cell: (u) => u.username },
          {
            title: t("users.roles"),
            cell: (u) =>
              u.assignments.length
                ? u.assignments.map((a) => (
                    <div key={a.id}>
                      {a.role_name} <span className="hint">{place(a)}</span>
                    </div>
                  ))
                : t("users.noRoles"),
          },
          { title: t("users.status"), cell: (u) => <Status value={u.status} /> },
        ]}
      />
    </Page>
  );
}
