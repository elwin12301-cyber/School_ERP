import { useTranslation } from "react-i18next";

import type { ReportCard as Issued, ResultContent } from "../../api/client";
import { useDates } from "../../app/dates";
import { Details } from "../../components";
import { useShare } from "../attendance/data";
import { inMarks, useMarkText, usePercent } from "./data";

type ExamResult = ResultContent["subjects"][number]["exams"][number];

/** The marks of each subject. With `working`, also how the percentage came about. */
export function Subjects({ content, marks = true, grades = true, working = false }: { content: ResultContent; marks?: boolean; grades?: boolean; working?: boolean }) {
  const { t } = useTranslation();
  const percent = usePercent();
  const markText = useMarkText();
  const exams = [...new Set(content.subjects.flatMap((s) => s.exams.map((e) => e.exam_name)))];
  const part = (e: ExamResult) =>
    e.parts.map((p) => (
      <span key={p.part_id} className="mark">
        {e.parts.length > 1 && <span>{p.name} </span>}
        {p.state === "mark" ? t("exams.card.of", { mark: inMarks(p.obtained), maximum: inMarks(p.maximum) }) : markText(p.state, null) || "–"}
      </span>
    ));
  return (
    <div className="wide-table" tabIndex={0} role="region" aria-label={t("exams.card.marksOf", { name: content.full_name })}>
      <table className="results">
        <thead>
          <tr>
            <th scope="col">{t("exams.card.subject")}</th>
            {marks && exams.map((name) => <th key={name} scope="col">{name}</th>)}
            {marks && <th scope="col">{t("exams.card.percent")}</th>}
            {grades && <th scope="col">{t("exams.grade")}</th>}
          </tr>
        </thead>
        <tbody>
          {content.subjects.map((s) => (
            <tr key={s.class_subject_id}>
              <th scope="row">
                {s.name}
                {!s.counted && <span className="hint">{t("exams.card.notCounted")}</span>}
                {s.counted && s.passed === false && <span className="hint">{t("exams.notPassed")}</span>}
              </th>
              {marks &&
                exams.map((name) => {
                  const e = s.exams.find((x) => x.exam_name === name);
                  return (
                    <td key={name}>
                      {e ? part(e) : "–"}
                      {working && e && s.exams.length > 1 && e.percent !== null && (
                        <span className="hint">{t("exams.card.weight", { percent: e.percent, weight: e.weight })}</span>
                      )}
                    </td>
                  );
                })}
              {marks && <td>{percent(s.percent)}</td>}
              {grades && <td>{s.grade ?? "–"}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** One report card as it was issued. Nothing is calculated here (FR-024). */
export function ReportCard({ card }: { card: Pick<Issued, "content" | "card" | "revision" | "issued_at"> }) {
  const { t } = useTranslation();
  const dates = useDates();
  const percent = usePercent();
  const share = useShare();
  const { content: c, card: shown } = card;
  const overall: [string, string][] = [
    ...(shown.marks ? [[t("exams.card.total"), percent(c.percent)] as [string, string]] : []),
    ...(shown.grades && c.grade ? [[t("exams.card.totalGrade"), c.grade] as [string, string]] : []),
    ...(c.passed !== null ? [[t("exams.card.result"), t(c.passed ? "exams.passed" : "exams.notPassed")] as [string, string]] : []),
    ...(shown.ranks && c.rank ? [[t("exams.rank"), String(c.rank)] as [string, string]] : []),
    ...(shown.attendance && c.attendance
      ? [
          [
            t("exams.card.attendance", { date: dates.date(c.attendance.until) }),
            share({ attended: c.attendance.attended, held: c.attendance.held, percentage: c.attendance.percent }),
          ] as [string, string],
        ]
      : []),
  ];
  return (
    <article className="card" aria-label={t("exams.card.of_", { name: c.full_name })}>
      <header>
        <div>
          <h2>{c.school_name}</h2>
          {c.campus_name !== c.school_name && <p>{c.campus_name}</p>}
        </div>
        <div className="card-kind">
          <p>
            <strong>{t("exams.card.title")}</strong>
          </p>
          <p>{[c.period_name, c.year_name].filter((x, i, all) => all.indexOf(x) === i).join(", ")}</p>
        </div>
      </header>
      {card.revision > 1 && <p className="revised">{t("exams.card.revised", { date: dates.day(card.issued_at) })}</p>}
      <Details
        items={[
          [t("students.name"), <strong>{c.full_name}</strong>],
          [t("students.number"), c.admission_number],
          [
            t("students.classAndSection"),
            c.section_name ? t("academics.classAndSection", { name: c.class_name, section: c.section_name }) : c.class_name,
          ],
          ...(c.roll_number ? [[t("students.roll"), c.roll_number] as [string, number]] : []),
        ]}
      />
      <Subjects content={c} marks={shown.marks} grades={shown.grades} />
      <Details items={overall} />
      {c.left_out.length > 0 && <p className="hint">{t("exams.card.leftOut", { names: c.left_out.join(", ") })}</p>}
      {shown.areas && c.areas.length > 0 && (
        <section>
          <h3>{t("exams.card.areas")}</h3>
          <Details items={c.areas.map((a) => [a.name, a.grade ?? "–"])} />
        </section>
      )}
      {shown.remarks && c.remark && (
        <section>
          <h3>{t("exams.remarks.remark")}</h3>
          <p>{c.remark}</p>
        </section>
      )}
      <ul className="signatures">
        {(["classTeacher", "principal", "parent"] as const).map((who) => (
          <li key={who}>{t(`exams.card.signatures.${who}`)}</li>
        ))}
      </ul>
      <p className="hint">{t("exams.card.issued", { date: dates.day(card.issued_at), school: c.school_name })}</p>
    </article>
  );
}
