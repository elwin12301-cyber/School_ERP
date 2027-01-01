import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, type ResultPreview, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, ConfirmDialog, EmptyState, LinkButton, Notice, Page, Section, Status, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { useOnce } from "../fees/data";
import { EXAMS, type Period, useExamData, usePercent, useSectionLabel, WithPeriod } from "./data";
import { sheetPath } from "./ExamsPage";
import { moment } from "./Release";
import { Subjects } from "./ReportCard";

/** Every result as it would be published, with what a person should look at first. */
export function PreviewPage() {
  return <WithPeriod>{({ section, period }) => <Preview key={period.id} section={section} period={period} />}</WithPeriod>;
}

type Section_ = Parameters<ReturnType<typeof useSectionLabel>>[0];

function Preview({ section, period }: { section: Section_; period: Period }) {
  const { t } = useTranslation();
  const label = useSectionLabel();
  const params = { path: { section_id: section.id }, query: { kind: period.kind, period_id: period.id } };
  const query = useExamData(["preview", section.id, period.id], () => send(api.GET("/sections/{section_id}/result-preview", { params })));
  return (
    <Page
      title={t("exams.preview.title", { section: label(section), period: period.name })}
      actions={<LinkButton to={`/exams/sections/${section.id}`}>{t("exams.section.back")}</LinkButton>}
    >
      <Loaded query={query}>
        {(found) => (
          <>
            <Missing found={found} />
            {found.students.length ? (
              <Results section={section} period={period} found={found} />
            ) : (
              !found.missing.length && <EmptyState>{t("exams.preview.nothing")}</EmptyState>
            )}
          </>
        )}
      </Loaded>
    </Page>
  );
}

function Missing({ found }: { found: ResultPreview }) {
  const { t } = useTranslation();
  if (!found.missing.length && !found.required_missing) return null;
  return (
    <Notice kind="error">
      {found.missing.length > 0 && (
        <>
          <p>{t("exams.preview.missing")}</p>
          <ul className="plain">
            {found.missing.map((s) => (
              <li key={sheetPath(s)}>
                <span>
                  <Link to={sheetPath(s)}>{[s.subject_name, s.exam_name].join(", ")}</Link> <Status value={s.status} />
                </span>
                <span className="hint">{s.teacher ?? t("exams.noTeacher")}</span>
              </li>
            ))}
          </ul>
        </>
      )}
      {found.required_missing > 0 && <p>{t("exams.preview.remarksMissing", { count: found.required_missing })}</p>}
    </Notice>
  );
}

function Results({ section, period, found }: { section: Section_; period: Period; found: ResultPreview }) {
  const { t } = useTranslation();
  const percent = usePercent();
  const once = useOnce();
  const [asking, setAsking] = useState(false);
  const [seen, setSeen] = useState(false);
  const [later, setLater] = useState("");
  const publish = useAction(
    () =>
      send(
        api.POST("/sections/{section_id}/publications", {
          params: { path: { section_id: section.id }, ...once },
          body: { kind: period.kind, period_id: period.id, digest: found.digest, release_at: moment(later) },
        }),
      ),
    { refresh: [EXAMS], success: t("exams.preview.done"), onDone: () => setAsking(false) },
  );
  const marked = found.students.filter((s) => s.notices.length);
  const shown = seen ? marked : found.students;
  const passed = found.students.filter((s) => s.content.passed).length;
  const complete = !found.missing.length && !found.required_missing;
  return (
    <>
      <Section title={t("exams.preview.results")}>
        <p>{t("exams.preview.summary", { passed, count: found.students.length })}</p>
        {marked.length > 0 && (
          <div>
            <Button aria-pressed={seen} onPress={() => setSeen(!seen)}>
              {t(seen ? "exams.preview.everyone" : "exams.preview.onlyMarked", { count: marked.length })}
            </Button>
          </div>
        )}
        <ul className="plain">
          {shown.map(({ student_id, content: c, notices }) => (
            <li key={student_id} className="work">
              <div>
                <span>
                  {c.roll_number && `${c.roll_number}. `}
                  <strong>{c.full_name}</strong>
                </span>
                <span>
                  {[percent(c.percent), c.grade, c.passed === null ? null : t(c.passed ? "exams.passed" : "exams.notPassed"), c.rank && t("exams.rankIs", { rank: c.rank })]
                    .filter(Boolean)
                    .join(", ")}
                </span>
              </div>
              {notices.length > 0 && (
                <ul className="notices">
                  {notices.map((n) => (
                    <li key={n}>{t(`exams.notices.${n}`)}</li>
                  ))}
                </ul>
              )}
              <details>
                <summary>{t("exams.preview.working", { name: c.full_name })}</summary>
                <Subjects content={c} working />
                {c.left_out.length > 0 && <p className="hint">{t("exams.card.leftOut", { names: c.left_out.join(", ") })}</p>}
                {c.areas.length > 0 && <p>{c.areas.map((a) => `${a.name}: ${a.grade ?? "–"}`).join(", ")}</p>}
                {c.remark && <p>{c.remark}</p>}
              </details>
            </li>
          ))}
        </ul>
      </Section>
      <div className="savebar">
        <div className="actions">
          <Button kind="primary" isDisabled={!complete} onPress={() => setAsking(true)}>
            {t("exams.preview.publish", { count: found.students.length })}
          </Button>
        </div>
        {!complete && <p className="hint">{t("exams.preview.notYet")}</p>}
      </div>
      {asking && (
        <ConfirmDialog
          title={t("exams.preview.publish", { count: found.students.length })}
          action={t("exams.preview.publishNow")}
          pending={publish.pending}
          error={publish.error}
          onConfirm={() => void publish.run()}
          onClose={() => {
            setAsking(false);
            publish.clear();
          }}
        >
          <p>{t("exams.preview.publishHint")}</p>
          <TextField name="release_at" type="datetime-local" label={t("exams.release.at")} hint={t("exams.release.hint")} value={later} onChange={setLater} />
        </ConfirmDialog>
      )}
    </>
  );
}
