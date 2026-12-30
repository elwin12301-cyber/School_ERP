import { useTranslation } from "react-i18next";

import { api, send } from "../../../api/client";
import { useDates } from "../../../app/dates";
import { Section, Status, Table, usePages } from "../../../components";

export function RecentSignIns() {
  const { t } = useTranslation();
  const dates = useDates();
  const pages = usePages(["sign-ins"], (cursor) =>
    send(api.GET("/me/sign-ins", { params: { query: { cursor, limit: 10 } } })),
  );
  return (
    <Section title={t("signIns.title")}>
      <p>{t("signIns.text")}</p>
      <Table
        label={t("signIns.title")}
        pages={pages}
        rowKey={(r) => `${r.occurred_at}${r.ip_address}`}
        empty={t("signIns.none")}
        columns={[
          { title: t("audit.when"), cell: (r) => dates.long(r.occurred_at) },
          { title: t("signIns.device"), cell: (r) => r.device_label },
          { title: t("signIns.address"), cell: (r) => r.ip_address },
          { title: t("audit.result"), cell: (r) => <Status value={r.succeeded ? "success" : "failed"} /> },
        ]}
      />
    </Section>
  );
}
