import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, send, type StudentSummary } from "../../api/client";
import { useAction } from "../../app/actions";
import { usePermissions } from "../../app/permissions";
import { Button, EmptyState, LinkButton, Loading, Notice, Page, Section, TextField } from "../../components";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, usePlaceText, useStudentSchools } from "../students/data";
import { useFees } from "./data";

export function FeesPage() {
  const { t } = useTranslation();
  const { canAnywhere } = usePermissions();
  const found = useStudentSchools("fee.view");
  const school = found.school;
  const waiting = useFees(
    ["requests", school?.id, "waiting"],
    () =>
      send(
        api.GET("/schools/{school_id}/fee-requests", {
          params: { path: { school_id: school?.id ?? "" }, query: { status: "waiting" } },
        }),
      ),
    !!school,
  );
  if (found.query.isPending) return <Loading />;
  if (!school) return <NotFound />;
  const forMe = waiting.data?.items.filter((r) => r.may_decide).length ?? 0;
  const links: [string, string, boolean][] = [
    ["/fees/overdue", "fees.overdue.title", true],
    ["/fees/requests", "fees.requests.title", true],
    ["/fees/reports", "fees.reports.title", true],
    ["/fees/online", "onlinePay.title", canAnywhere("payment.view")],
    ["/fees/my-day", "fees.day.title", canAnywhere("fee.collect")],
    ["/fees/charge", "fees.charge.title", canAnywhere("fee.charge")],
    ["/fees/setup", "fees.setup.title", true],
  ];
  return (
    <Page title={t("fees.title")}>
      <SchoolChoice found={found} />
      {forMe > 0 && (
        <Notice>
          <p>{t("fees.requests.forYou", { count: forMe })}</p>
          <LinkButton to={`/fees/requests?school=${school.id}`}>{t("fees.requests.open")}</LinkButton>
        </Notice>
      )}
      <FindStudent />
      <Section title={t("fees.more")}>
        <div className="actions">
          {links
            .filter(([, , allowed]) => allowed)
            .map(([to, text]) => (
              <LinkButton key={to} to={`${to}?school=${school.id}`}>
                {t(text)}
              </LinkButton>
            ))}
        </div>
      </Section>
    </Page>
  );
}

export function useFind() {
  const [rows, setRows] = useState<StudentSummary[] | null>(null);
  const search = useAction(
    (text: string) => send(api.POST("/students/search", { body: { text, limit: 20 } })),
    { onDone: (page) => setRows(page.items) },
  );
  return { rows, search, clear: () => setRows(null) };
}

function FindStudent() {
  const { t } = useTranslation();
  const placeText = usePlaceText();
  const { rows, search } = useFind();
  return (
    <Section title={t("fees.find")}>
      <form
        role="search"
        className="filters"
        onSubmit={(e) => {
          e.preventDefault();
          void search.run((new FormData(e.currentTarget).get("text") as string).trim());
        }}
      >
        <TextField name="text" type="search" label={t("students.find")} hint={t("students.findHint")} isRequired minLength={2} autoFocus />
        <Button type="submit" kind="primary" isPending={search.pending}>
          {t("common.search")}
        </Button>
      </form>
      {rows?.length === 0 && <EmptyState>{t("students.none")}</EmptyState>}
      <ul className="plain">
        {rows?.map((s) => (
          <li key={s.id}>
            <span>
              <Link to={`/fees/students/${s.id}`}>{s.full_name}</Link>
              <span className="hint">{[s.admission_number, placeText(s.place)].join(", ")}</span>
            </span>
            {s.main_contact && <span className="hint">{s.main_contact.full_name}</span>}
          </li>
        ))}
      </ul>
    </Section>
  );
}
