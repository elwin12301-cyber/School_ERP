import { useTranslation } from "react-i18next";

import { api, type FamilyChild, send } from "../../api/client";
import { useDates } from "../../app/dates";
import { EmptyState, Section } from "../../components";
import { Loaded } from "../academics/data";
import { ChildPage, useFamilyData, WithChild } from "./data";

/** Coming exam papers of the child, by exam. */
export function ExamPapersPage() {
  return <WithChild>{(child) => <Papers child={child} />}</WithChild>;
}

function Papers({ child }: { child: FamilyChild }) {
  const { t } = useTranslation();
  const dates = useDates();
  const query = useFamilyData(["papers", child.student_id], () =>
    send(api.GET("/family/children/{student_id}/exam-papers", { params: { path: { student_id: child.student_id } } })),
  );
  return (
    <ChildPage child={child} title={t("family.exams.title")}>
      <Loaded query={query}>
        {(rows) =>
          rows.length ? (
            <>
              {[...new Set(rows.map((r) => r.exam_name))].map((exam) => (
                <Section key={exam} title={exam}>
                  <ul className="plain">
                    {rows
                      .filter((r) => r.exam_name === exam)
                      .map((r) => (
                        <li key={`${r.subject_name} ${r.title} ${r.on} ${r.starts_at}`}>
                          <span>
                            <strong>{[r.subject_name, r.title].filter(Boolean).join(", ")}</strong>
                            {r.room && <span className="hint">{t("family.exams.room", { room: r.room })}</span>}
                          </span>
                          <span>{t("family.exams.time", { date: dates.date(r.on), from: r.starts_at, to: r.ends_at })}</span>
                        </li>
                      ))}
                  </ul>
                </Section>
              ))}
            </>
          ) : (
            <EmptyState>{t("family.exams.none")}</EmptyState>
          )
        }
      </Loaded>
    </ChildPage>
  );
}
