import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import { api, send } from "../../api/client";
import { useDates } from "../../app/dates";
import { EmptyState, LinkButton, Page, Section, Status } from "../../components";
import { Loaded } from "../academics/data";
import { type Period, useExamData, useSectionLabel, useSectionRights, WithSection } from "./data";
import { Release } from "./Release";

/** One section: what can be done and seen for each exam, each term and the year. */
export function SectionExams() {
  const { t } = useTranslation();
  const label = useSectionLabel();
  const { id = "" } = useParams();
  return (
    <WithSection id={id}>
      {({ section, year, periods }) => (
        <Page
          title={t("exams.section.title", { section: label(section) })}
          actions={<LinkButton to="/exams">{t("exams.back")}</LinkButton>}
        >
          <p>{year.name}</p>
          {periods.length ? <Periods section={section} periods={periods} /> : <EmptyState>{t("exams.noExams")}</EmptyState>}
        </Page>
      )}
    </WithSection>
  );
}

function Periods({ section, periods }: { section: Parameters<typeof useSectionRights>[0]; periods: Period[] }) {
  const { t } = useTranslation();
  const dates = useDates();
  const may = useSectionRights(section);
  const params = { path: { section_id: section.id } };
  const query = useExamData(["publications", section.id], () => send(api.GET("/sections/{section_id}/publications", { params })));
  const publishes = may("result.publish") && may("result.view_all");
  return (
    <Loaded query={query}>
      {(rows) => (
        <>
          {(["exam", "term", "year"] as const).map((kind) => {
            const own = periods.filter((p) => p.kind === kind);
            if (!own.length) return null;
            return (
              <Section key={kind} title={t(`exams.kinds.${kind}`)}>
                <ul className="plain">
                  {own.map((p) => {
                    const done = rows.find((r) => r.period_id === p.id);
                    const path = `/exams/sections/${section.id}/${p.kind}/${p.id}`;
                    return (
                      <li key={p.id}>
                        <span>
                          {p.name} <Status value={done ? "published" : "notPublished"} />
                          {done && <span className="hint">{t("exams.publishedBy", { name: done.by, date: dates.long(done.at) })}</span>}
                          {done && <Release publicationId={done.id} changes={publishes} />}
                        </span>
                        <span className="actions">
                          <LinkButton to={`${path}/remarks`}>{t("exams.remarks.title")}</LinkButton>
                          {publishes && (
                            <LinkButton to={`${path}/preview`} kind={done ? "secondary" : "primary"}>
                              {t("exams.preview.open")}
                            </LinkButton>
                          )}
                          {done && <LinkButton to={`${path}/cards`}>{t("exams.cards.title")}</LinkButton>}
                          {done && <LinkButton to={`${path}/results`}>{t("exams.results.title")}</LinkButton>}
                        </span>
                      </li>
                    );
                  })}
                </ul>
              </Section>
            );
          })}
        </>
      )}
    </Loaded>
  );
}
