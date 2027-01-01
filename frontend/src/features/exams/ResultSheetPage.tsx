import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type ReportCard, type SchoolSection, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { usePermissions } from "../../app/permissions";
import { Button, EmptyState, LinkButton, Page, Section } from "../../components";
import { Loaded } from "../academics/data";
import { saveFile } from "../students/data";
import { CorrectionForm } from "./CorrectionForm";
import { type Period, useExamData, usePercent, useSectionLabel, useSectionRights, WithPeriod } from "./data";

export function ResultSheetPage() {
  return <WithPeriod>{({ section, period }) => <Sheet section={section} period={period} />}</WithPeriod>;
}

function Sheet({ section, period }: { section: SchoolSection; period: Period }) {
  const { t } = useTranslation();
  const label = useSectionLabel();
  const percent = usePercent();
  const may = useSectionRights(section);
  const { canAnywhere } = usePermissions();
  const [asking, setAsking] = useState<ReportCard | null>(null);
  const params = { path: { section_id: section.id }, query: { kind: period.kind, period_id: period.id } };
  const query = useExamData(["results", section.id, period.id], () => send(api.GET("/sections/{section_id}/results", { params })));
  const download = useAction(
    async () => {
      const data = await send(api.GET("/sections/{section_id}/results/file", { params, parseAs: "blob" }));
      saveFile(data as unknown as Blob, `results-${label(section)}-${period.name}.xlsx`);
    },
    { success: t("students.export.done") },
  );
  const title = t("exams.results.of", { section: label(section), period: period.name });
  return (
    <Page
      title={title}
      actions={
        <>
          {may("result.export") && may("result.view_all") && (
            <Button isPending={download.pending} onPress={() => void download.run()}>
              {t("students.export.action")}
            </Button>
          )}
          <LinkButton to={`/exams/sections/${section.id}`}>{t("exams.section.back")}</LinkButton>
        </>
      }
    >
      <Loaded query={query}>
        {({ subjects, students }) => {
          if (!students.length) return <EmptyState>{t("exams.cards.none")}</EmptyState>;
          const whole = students.some((s) => s.content.percent !== null);
          const ranked = students.some((s) => s.content.rank);
          return (
            <>
              <div className="wide-table" tabIndex={0} role="region" aria-label={title}>
                <table>
                  <thead>
                    <tr>
                      <th scope="col">{t("students.name")}</th>
                      {subjects.map((s) => (
                        <th key={s.class_subject_id} scope="col">
                          {s.name}
                        </th>
                      ))}
                      {whole && <th scope="col">{t("exams.card.total")}</th>}
                      {whole && <th scope="col">{t("exams.card.result")}</th>}
                      {ranked && <th scope="col">{t("exams.rank")}</th>}
                      {canAnywhere("result.correct") && <th scope="col">{t("exams.corrections.correction")}</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {students.map((r) => (
                      <tr key={r.id}>
                        <th scope="row">
                          {r.content.roll_number && `${r.content.roll_number}. `}
                          {r.content.full_name}
                        </th>
                        {subjects.map((s) => {
                          const own = r.content.subjects.find((x) => x.class_subject_id === s.class_subject_id);
                          return (
                            <td key={s.class_subject_id} className={own?.passed === false ? "absent" : undefined}>
                              {own ? [percent(own.percent), own.grade].filter(Boolean).join(" ") : "–"}
                            </td>
                          );
                        })}
                        {whole && <td>{[percent(r.content.percent), r.content.grade].filter(Boolean).join(" ")}</td>}
                        {whole && <td>{r.content.passed === null ? "–" : t(r.content.passed ? "exams.passed" : "exams.notPassed")}</td>}
                        {ranked && <td>{r.content.rank ?? "–"}</td>}
                        {canAnywhere("result.correct") && (
                          <td>
                            {r.open_correction ? (
                              t("status.waiting")
                            ) : (
                              <Button kind="quiet" aria-label={t("exams.corrections.askNamed", { name: r.content.full_name })} onPress={() => setAsking(r)}>
                                {t("exams.corrections.askShort")}
                              </Button>
                            )}
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Section title={t("exams.results.subjects")}>
                <ul className="plain">
                  {subjects.map((s) => (
                    <li key={s.class_subject_id}>
                      <span>
                        {s.name}
                        <span className="hint">
                          {Object.entries(s.grades)
                            .map(([grade, count]) => t("exams.results.gradeCount", { grade, number: count }))
                            .join(", ")}
                        </span>
                      </span>
                      <span>
                        {t("exams.results.figures", { average: percent(s.average), highest: percent(s.highest), lowest: percent(s.lowest), passed: s.passed })}
                      </span>
                    </li>
                  ))}
                </ul>
              </Section>
              {asking && <CorrectionForm card={asking} onClose={() => setAsking(null)} />}
            </>
          );
        }}
      </Loaded>
    </Page>
  );
}
