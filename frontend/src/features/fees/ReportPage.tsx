import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { today, useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, Details, EmptyState, LinkButton, Loading, Page, Section, SelectField, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { saveFile, SchoolChoice, useStudentSchools } from "../students/data";
import { METHODS, useFees, useMoney } from "./data";

const GROUPS = ["day", "method", "fee_head", "class", "collector"] as const;
type Group = (typeof GROUPS)[number];

export function ReportPage() {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const { canAnywhere } = usePermissions();
  const found = useStudentSchools("fee.view");
  const [from, setFrom] = useState(`${today().slice(0, 8)}01`);
  const [to, setTo] = useState(today());
  const [group, setGroup] = useState<Group>("day");
  const path = { school_id: found.school?.id ?? "" };
  const query = useFees(
    ["report", path.school_id, from, to, group],
    () => send(api.GET("/schools/{school_id}/fee-report", { params: { path, query: { from, to, group } } })),
    !!found.school && from <= to,
  );
  const download = useAction(
    async () => {
      const data = await send(
        api.GET("/schools/{school_id}/fee-report/file", { params: { path, query: { from, to } }, parseAs: "blob" }),
      );
      saveFile(data as unknown as Blob, `fees-${from}-${to}.xlsx`);
    },
    { success: t("students.export.done") },
  );
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  const label = (text: string) => {
    if (group === "day") return dates.date(text);
    const method = [...METHODS, "online" as const].find((m) => m === text);
    return group === "method" && method ? t(`fees.methods.${method}`) : text;
  };
  return (
    <Page title={t("fees.reports.title")} actions={<LinkButton to="/fees">{t("fees.back")}</LinkButton>}>
      <div className="filters">
        <SchoolChoice found={found} />
        <TextField type="date" label={t("audit.from")} value={from} isRequired onChange={(v) => v && setFrom(v)} />
        <TextField type="date" label={t("audit.to")} value={to} isRequired onChange={(v) => v && setTo(v)} />
        <SelectField
          label={t("fees.reports.by")}
          value={group}
          onChange={(e) => setGroup(e.target.value as Group)}
          options={GROUPS.map((g) => ({ value: g, label: t(`fees.reports.groups.${g}`) }))}
        />
        {canAnywhere("fee.export") && (
          <Button isPending={download.pending} onPress={() => void download.run()}>
            {t("students.export.action")}
          </Button>
        )}
      </div>
      {from > to && <EmptyState>{t("fees.reports.order")}</EmptyState>}
      {from <= to && (
        <Loaded query={query}>
          {(report) => (
            <>
              <Details
                items={[
                  [t("fees.reports.collected"), money(report.collected)],
                  [t("fees.reports.returned"), money(report.returned)],
                  [t("fees.reports.net"), <strong>{money(report.net)}</strong>],
                  [t("fees.reports.concessions"), money(report.concessions)],
                  [t("fees.reports.lateLeft"), money(report.late_fees_left_out)],
                ]}
              />
              <Section title={t(`fees.reports.groups.${group}`)}>
                {!report.rows.length && <EmptyState>{t("fees.reports.none")}</EmptyState>}
                <ul className="plain">
                  {report.rows.map((r) => (
                    <li key={r.label}>
                      <span>{label(r.label)}</span>
                      <span>{t("fees.day.receipts", { count: r.receipts, amount: money(r.amount) })}</span>
                    </li>
                  ))}
                </ul>
              </Section>
            </>
          )}
        </Loaded>
      )}
    </Page>
  );
}
