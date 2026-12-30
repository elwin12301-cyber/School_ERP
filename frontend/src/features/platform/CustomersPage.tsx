import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, type PlatformOrganization, send } from "../../api/client";
import { useDates } from "../../app/dates";
import { Button, LinkButton, Page, SelectField, Status, Table, TextField, usePages } from "../../components";

type Filters = { q?: string; status?: PlatformOrganization["status"] };

export function CustomersPage() {
  const { t } = useTranslation();
  const dates = useDates();
  const [filters, setFilters] = useState<Filters>({});
  const pages = usePages(["customers", filters], (cursor) =>
    send(api.GET("/platform/organizations", { params: { query: { ...filters, cursor } } })),
  );
  const onboard = (
    <LinkButton to="/customers/new" kind="primary">
      {t("platform.onboard")}
    </LinkButton>
  );
  return (
    <Page title={t("platform.customers")} actions={onboard}>
      <form
        role="search"
        className="filters"
        onSubmit={(event) => {
          event.preventDefault();
          const data = new FormData(event.currentTarget);
          setFilters({
            q: (data.get("q") as string).trim() || undefined,
            status: ((data.get("status") as string) || undefined) as Filters["status"],
          });
        }}
      >
        <TextField name="q" type="search" label={t("platform.search")} />
        <SelectField
          name="status"
          label={t("users.status")}
          options={[
            { value: "", label: t("common.any") },
            { value: "active", label: t("status.active") },
            { value: "suspended", label: t("status.suspended") },
          ]}
        />
        <Button type="submit">{t("common.search")}</Button>
      </form>
      <Table
        label={t("platform.customers")}
        pages={pages}
        rowKey={(o) => o.id}
        empty={t(Object.values(filters).some(Boolean) ? "platform.noMatch" : "platform.none")}
        columns={[
          { title: t("platform.organization"), cell: (o) => <Link to={`/customers/${o.id}`}>{o.name}</Link> },
          { title: t("platform.address"), cell: (o) => <span dir="ltr">{o.slug}</span> },
          { title: t("platform.schools"), cell: (o) => o.schools.length },
          { title: t("platform.since"), cell: (o) => dates.day(o.created_at) },
          { title: t("users.status"), cell: (o) => <Status value={o.status} /> },
        ]}
      />
    </Page>
  );
}
