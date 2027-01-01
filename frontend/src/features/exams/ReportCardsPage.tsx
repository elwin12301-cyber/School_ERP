import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";

import { api, type ReportCard as Issued, send } from "../../api/client";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, EmptyState, LinkButton, Notice, Page, Section, SelectField, Status } from "../../components";
import { Loaded } from "../academics/data";
import { useStudent } from "../students/data";
import { CorrectionForm } from "./CorrectionForm";
import { type Period, useExamData, useSectionLabel, WithPeriod } from "./data";
import { ReportCard } from "./ReportCard";

/** All report cards of a section, one below the other, each on its own sheet of paper. */
export function ReportCardsPage() {
  return <WithPeriod>{({ section, period }) => <Cards section={section} period={period} />}</WithPeriod>;
}

function Cards({ section, period }: { section: Parameters<ReturnType<typeof useSectionLabel>>[0]; period: Period }) {
  const { t } = useTranslation();
  const label = useSectionLabel();
  const [only, setOnly] = useState("");
  const params = { path: { section_id: section.id }, query: { kind: period.kind, period_id: period.id } };
  const query = useExamData(["cards", section.id, period.id], () => send(api.GET("/sections/{section_id}/report-cards", { params })));
  return (
    <Page
      title={t("exams.cards.of", { section: label(section), period: period.name })}
      actions={
        <>
          <Button kind="primary" onPress={() => window.print()}>
            {t("exams.cards.print")}
          </Button>
          <LinkButton to={`/exams/sections/${section.id}`}>{t("exams.section.back")}</LinkButton>
        </>
      }
    >
      <Loaded query={query}>
        {(rows) => (
          <>
            <div className="filters no-print">
              <SelectField
                label={t("exams.cards.show")}
                value={only}
                onChange={(e) => setOnly(e.target.value)}
                options={[
                  { value: "", label: t("exams.cards.everyone", { count: rows.length }) },
                  ...rows.map((c) => ({ value: c.id, label: c.content.full_name })),
                ]}
              />
            </div>
            {!rows.length && <EmptyState>{t("exams.cards.none")}</EmptyState>}
            {rows
              .filter((c) => !only || c.id === only)
              .map((c) => (
                <WithActions key={c.id} card={c} />
              ))}
          </>
        )}
      </Loaded>
    </Page>
  );
}

function WithActions({ card }: { card: Issued }) {
  const { t } = useTranslation();
  const { canAnywhere } = usePermissions();
  const [asking, setAsking] = useState(false);
  return (
    <div className="issued">
      <ReportCard card={card} />
      <div className="actions no-print">
        {card.open_correction ? (
          <Link to="/exams/corrections">{t("exams.corrections.waitingHere")}</Link>
        ) : (
          card.latest &&
          canAnywhere("result.correct") && (
            <Button aria-label={t("exams.corrections.askNamed", { name: card.content.full_name })} onPress={() => setAsking(true)}>
              {t("exams.corrections.askShort")}
            </Button>
          )
        )}
      </div>
      {asking && <CorrectionForm card={card} onClose={() => setAsking(false)} />}
    </div>
  );
}

/** Every report card of one student that the person may see, also those that were replaced. */
export function StudentCards() {
  const { t } = useTranslation();
  const dates = useDates();
  const { id = "" } = useParams();
  const student = useStudent(id);
  const query = useExamData(["student", id], () => send(api.GET("/students/{student_id}/report-cards", { params: { path: { student_id: id } } })));
  return (
    <Loaded query={student}>
      {(s) => (
        <Page title={t("exams.cards.ofStudent", { name: s.full_name })} actions={<LinkButton to={`/students/${id}`}>{t("exams.cards.toStudent")}</LinkButton>}>
          <Loaded query={query}>
            {(rows) =>
              rows.length ? (
                <ul className="plain">
                  {rows.map((c) => (
                    <li key={c.id}>
                      <span>
                        <Link to={`/exams/cards/${c.id}`}>{[c.content.period_name, c.content.year_name].join(", ")}</Link>
                        <span className="hint">{t("exams.cards.issued", { date: dates.long(c.issued_at) })}</span>
                      </span>
                      <span>
                        {c.revision > 1 && t("exams.cards.revision", { number: c.revision })} {!c.latest && <Status value="replaced" />}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState>{t("exams.cards.noneYet")}</EmptyState>
              )
            }
          </Loaded>
        </Page>
      )}
    </Loaded>
  );
}

export function CardPage() {
  const { t } = useTranslation();
  const { id = "" } = useParams();
  const query = useExamData(["card", id], () => send(api.GET("/report-cards/{report_card_id}", { params: { path: { report_card_id: id } } })));
  return (
    <Loaded query={query}>
      {(card) => (
        <Page
          title={t("exams.card.of_", { name: card.content.full_name })}
          actions={
            <>
              <Button kind="primary" onPress={() => window.print()}>
                {t("exams.cards.print")}
              </Button>
              <LinkButton to={`/exams/students/${card.student_id}`}>{t("exams.cards.all")}</LinkButton>
            </>
          }
        >
          {!card.latest && (
            <div className="no-print">
              <Notice>{t("exams.cards.replaced")}</Notice>
            </div>
          )}
          <WithActions card={card} />
        </Page>
      )}
    </Loaded>
  );
}

/** On the student page: the newest report cards. */
export function StudentResults({ studentId }: { studentId: string }) {
  const { t } = useTranslation();
  const { canAnywhere } = usePermissions();
  const params = { path: { student_id: studentId } };
  const query = useExamData(["student", studentId], () => send(api.GET("/students/{student_id}/report-cards", { params })), canAnywhere("result.view"));
  const rows = (query.data ?? []).filter((c) => c.latest);
  if (!rows.length) return null;
  return (
    <Section title={t("exams.cards.title")}>
      <ul className="plain">
        {rows.slice(0, 5).map((c) => (
          <li key={c.id}>
            <Link to={`/exams/cards/${c.id}`}>{[c.content.period_name, c.content.year_name].join(", ")}</Link>
          </li>
        ))}
      </ul>
      <div>
        <LinkButton to={`/exams/students/${studentId}`}>{t("exams.cards.all")}</LinkButton>
      </div>
    </Section>
  );
}
