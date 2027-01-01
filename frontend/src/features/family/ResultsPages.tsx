import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";

import { api, type FamilyChild, type ReportCard as Issued, send } from "../../api/client";
import { useDates } from "../../app/dates";
import { EmptyState, LinkButton } from "../../components";
import { Loaded } from "../academics/data";
import { ReportCard } from "../exams/ReportCard";
import { ChildPage, useFamilyData, WithChild } from "./data";
import { FileButton } from "./FileButton";

export function ResultsPage() {
  return <WithChild>{(child) => <Results child={child} />}</WithChild>;
}

function Results({ child }: { child: FamilyChild }) {
  const { t } = useTranslation();
  const dates = useDates();
  const query = useFamilyData(["results", child.student_id], () =>
    send(api.GET("/family/children/{student_id}/results", { params: { path: { student_id: child.student_id } } })),
  );
  return (
    <ChildPage child={child} title={t("family.results.title")}>
      <Loaded query={query}>
        {(rows) =>
          rows.length ? (
            <ul className="plain">
              {rows.map((r) => (
                <li key={r.report_card_id}>
                  <span>
                    <Link to={`/family/${child.student_id}/results/${r.report_card_id}`}>
                      {[r.period_name, r.year_name].filter((x, i, all) => all.indexOf(x) === i).join(", ")}
                    </Link>
                    <span className="hint">{t("exams.cards.issued", { date: dates.day(r.issued_at) })}</span>
                  </span>
                  {r.revised && <span>{t("family.results.revised")}</span>}
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState>{t("family.results.none")}</EmptyState>
          )
        }
      </Loaded>
    </ChildPage>
  );
}

export function CardPage() {
  return <WithChild>{(child) => <Card child={child} />}</WithChild>;
}

function Card({ child }: { child: FamilyChild }) {
  const { t } = useTranslation();
  const { card: id = "" } = useParams();
  const params = { path: { student_id: child.student_id, report_card_id: id } };
  const query = useFamilyData(["card", child.student_id, id], () => send(api.GET("/family/children/{student_id}/results/{report_card_id}", { params })));
  return (
    <Loaded query={query}>
      {(found) => {
        const content = found.content as Issued["content"] & { card: Issued["card"] };
        return (
          <ChildPage
            child={child}
            title={t("exams.card.title")}
            actions={
              <>
                <FileButton
                  name={`report-card-${content.period_name}.pdf`}
                  load={() => send(api.GET("/family/children/{student_id}/results/{report_card_id}/file", { params, parseAs: "blob" }))}
                />
                <LinkButton to={`/family/${child.student_id}/results`}>{t("family.results.all")}</LinkButton>
              </>
            }
          >
            <ReportCard card={{ content, card: content.card, revision: found.revised ? 2 : 1, issued_at: found.issued_at }} />
          </ChildPage>
        );
      }}
    </Loaded>
  );
}
