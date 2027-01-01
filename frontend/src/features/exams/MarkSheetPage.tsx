import { useQueryClient } from "@tanstack/react-query";
import { type KeyboardEvent, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import { api, ApiError, type MarkSheet, type MarkState, type SaveProblem, send, type StudentSummary } from "../../api/client";
import { useAction, useAnnounce, useErrorText } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, ConfirmDialog, Dialog, EmptyState, Form, LinkButton, Notice, Page, Section, Status, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { useSectionOf } from "../attendance/data";
import { useFind } from "../fees/FeesPage";
import { usePlaceText, useSectionName } from "../students/data";
import { EXAMS, inMarks, toMark, useExamData, useSectionRights } from "./data";

type Where = { exam_id: string; section_id: string; class_subject_id: string };
type Row = MarkSheet["students"][number];
const key = (w: Where) => ["sheet", w.exam_id, w.section_id, w.class_subject_id];

export function MarkSheetPage() {
  const { t } = useTranslation();
  const { exam = "", section = "", subject = "" } = useParams();
  const where = { exam_id: exam, section_id: section, class_subject_id: subject };
  const name = useSectionName();
  const query = useExamData(key(where), () =>
    send(api.GET("/exams/{exam_id}/sections/{section_id}/subjects/{class_subject_id}/marks", { params: { path: where } })),
  );
  return (
    <Loaded query={query}>
      {(sheet) => (
        <Page
          title={t("exams.sheetOf", { subject: sheet.summary.subject_name, section: name(sheet.summary) })}
          actions={<LinkButton to="/exams">{t("exams.back")}</LinkButton>}
        >
          <p>
            {sheet.summary.exam_name} <Status value={sheet.summary.status} />
            {sheet.summary.teacher && <span className="hint">{t("exams.teacher", { name: sheet.summary.teacher })}</span>}
          </p>
          {sheet.return_note && (
            <Notice>
              <p>{t("exams.sheet.returned", { note: sheet.return_note })}</p>
            </Notice>
          )}
          {sheet.students.length ? (
            <Marks key={`${exam} ${section} ${subject}`} where={where} sheet={sheet} />
          ) : (
            <EmptyState>{t("exams.sheet.nobody")}</EmptyState>
          )}
          <Others where={where} sheet={sheet} />
          <History where={where} version={sheet.version} />
        </Page>
      )}
    </Loaded>
  );
}

type Read = { state: MarkState; value: number | null } | null;

/** "45.5", "A" for absent, "E" for exempt, or nothing. Null if it is none of these. */
function read(text: string): Read {
  const clean = text.trim().toLowerCase();
  if (!clean) return { state: "empty", value: null };
  if (/^a(b|bs|bsent)?$/.test(clean)) return { state: "absent", value: null };
  if (/^e(x|xempt)?$/.test(clean)) return { state: "exempt", value: null };
  const value = toMark(clean);
  return value === null ? null : { state: "mark", value };
}

const LETTERS = { absent: "A", exempt: "E", empty: "" };
const write = (state: MarkState, value: number | null | undefined) => (state === "mark" ? inMarks(value) : LETTERS[state]);

/** What is typed stays here until the server confirms it. It is never stored on the device. */
function Marks({ where, sheet }: { where: Where; sheet: MarkSheet }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const announce = useAnnounce();
  const client = useQueryClient();
  const table = useRef<HTMLTableElement>(null);
  const [typed, setTyped] = useState<Record<string, string>>({});
  const [problems, setProblems] = useState<SaveProblem[]>([]);
  const [asking, setAsking] = useState<"submit" | "return" | null>(null);
  const may = (what: MarkSheet["can"][number]) => sheet.can.includes(what);
  const editable = may("enter");
  const params = { path: where };

  const saved = (s: Row, part: string) => {
    const mark = s.marks.find((m) => m.part_id === part);
    return mark ? write(mark.state, mark.value) : "";
  };
  const text = (s: Row, part: string) => typed[`${s.student_id} ${part}`] ?? saved(s, part);
  const wrong = (s: Row, part: { id: string; maximum: number }) => {
    const found = read(text(s, part.id));
    if (!found) return t("exams.sheet.unreadable");
    return (found.value ?? 0) > part.maximum ? t("exams.sheet.above", { maximum: inMarks(part.maximum) }) : null;
  };
  const changed = sheet.students.filter((s) => sheet.parts.some((p) => text(s, p.id) !== saved(s, p.id)));
  const unreadable = sheet.students.some((s) => sheet.parts.some((p) => wrong(s, p)));
  const missing = sheet.students.filter((s) => sheet.parts.some((p) => !text(s, p.id).trim()));
  useWarning(changed.length > 0);

  const send_ = async (): Promise<MarkSheet> => {
    if (!changed.length) return sheet;
    const students = changed.map((s) => ({
      student_id: s.student_id,
      version: s.version,
      marks: sheet.parts.map((p) => ({ part_id: p.id, ...(read(text(s, p.id)) ?? { state: "empty" as const, value: null }) })),
    }));
    const url = "/exams/{exam_id}/sections/{section_id}/subjects/{class_subject_id}/marks";
    const result = await send(api.PUT(url, { params, body: { students } }));
    const kept = new Set(result.problems.map((p) => p.student_id));
    client.setQueryData([EXAMS, ...key(where)], result.sheet);
    setProblems(result.problems);
    setTyped(Object.fromEntries(Object.entries(typed).filter(([k]) => kept.has(k.split(" ")[0] ?? ""))));
    if (result.problems.length) throw new ApiError(409, "some_kept", t("exams.sheet.someKept", { count: kept.size }));
    return result.sheet;
  };
  const save = useAction(send_, { refresh: [EXAMS], success: t("exams.sheet.saved") });
  const submit = useAction(
    async () => {
      const latest = await send_();
      const url = "/exams/{exam_id}/sections/{section_id}/subjects/{class_subject_id}/marks/submit";
      await send(api.POST(url, { params, body: { version: Math.max(latest.version, 1) } }));
    },
    { refresh: [EXAMS], onDone: () => (setAsking(null), announce(t("exams.sheet.submitted"))) },
  );
  const giveBack = useAction(
    (note: string) => {
      const url = "/exams/{exam_id}/sections/{section_id}/subjects/{class_subject_id}/marks/return";
      return send(api.POST(url, { params, body: { version: sheet.version, note } }));
    },
    { refresh: [EXAMS], success: t("exams.sheet.returnedDone"), onDone: () => setAsking(null) },
  );

  const set = (s: Row, parts: string[], value: string) => {
    setProblems(problems.filter((p) => p.student_id !== s.student_id));
    setTyped({ ...typed, ...Object.fromEntries(parts.map((p) => [`${s.student_id} ${p}`, value])) });
  };
  /** Enter and the arrows go down the column, as in a spreadsheet. */
  const move = (e: KeyboardEvent, row: number, column: number) => {
    const step = { Enter: e.shiftKey ? -1 : 1, ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (!step) return;
    e.preventDefault();
    const next = table.current?.querySelector<HTMLInputElement>(`[data-cell="${row + step} ${column}"]`);
    next?.focus();
    next?.select();
  };
  const others = submit.error?.fields.others;
  return (
    <>
      {editable && <p className="hint">{t("exams.sheet.help")}</p>}
      <table className="marksheet" ref={table}>
        <thead>
          <tr>
            <th scope="col">{t("students.name")}</th>
            {sheet.parts.map((p) => (
              <th key={p.id} scope="col">
                {t("exams.sheet.partOf", { name: p.name, maximum: inMarks(p.maximum) })}
                {p.pass_mark !== null && <span className="hint">{t("exams.sheet.toPass", { mark: inMarks(p.pass_mark) })}</span>}
              </th>
            ))}
            {editable && <th scope="col">{t("exams.sheet.presence")}</th>}
          </tr>
        </thead>
        <tbody>
          {sheet.students.map((s, row) => {
            const problem = problems.find((p) => p.student_id === s.student_id);
            const whole = (["absent", "exempt"] as const).find((x) => sheet.parts.every((p) => read(text(s, p.id))?.state === x));
            return (
              <tr key={s.student_id} className={problem ? "problem" : undefined}>
                <th scope="row">
                  {s.roll_number && `${s.roll_number}. `}
                  {s.full_name}
                  {problem && (
                    <span className="field-error" role="alert">
                      {t(`exams.sheet.problems.${problem.code}`)}
                    </span>
                  )}
                </th>
                {sheet.parts.map((p, column) => {
                  const error = wrong(s, p);
                  const id = `error-${s.student_id}-${p.id}`;
                  return (
                    <td key={p.id} data-title={t("exams.sheet.partOf", { name: p.name, maximum: inMarks(p.maximum) })}>
                      {editable ? (
                        <div>
                          <input
                            data-cell={`${row} ${column}`}
                            aria-label={t("exams.sheet.markOf", { part: p.name, name: s.full_name })}
                            aria-invalid={error ? true : undefined}
                            aria-describedby={error ? id : undefined}
                            inputMode="decimal"
                            autoComplete="off"
                            maxLength={7}
                            value={text(s, p.id)}
                            onChange={(e) => set(s, [p.id], e.target.value)}
                            onKeyDown={(e) => move(e, row, column)}
                          />
                          {error && (
                            <span className="field-error" id={id}>
                              {error}
                            </span>
                          )}
                        </div>
                      ) : (
                        text(s, p.id) || "–"
                      )}
                    </td>
                  );
                })}
                {editable && (
                  <td data-title={t("exams.sheet.presence")}>
                    <select
                      aria-label={t("exams.sheet.presenceOf", { name: s.full_name })}
                      value={whole ?? "mark"}
                      onChange={(e) =>
                        set(
                          s,
                          sheet.parts.map((p) => p.id),
                          e.target.value === "mark" ? "" : LETTERS[e.target.value as "absent"],
                        )
                      }
                    >
                      {(["mark", "absent", "exempt"] as const).map((x) => (
                        <option key={x} value={x}>
                          {t(`exams.states.${x}`)}
                        </option>
                      ))}
                    </select>
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
      {(editable || may("return")) && (
        <div className="savebar">
          {editable && (
            <p role="status">
              {changed.length
                ? t("exams.sheet.unsaved", { count: changed.length })
                : missing.length
                  ? t("exams.sheet.left", { count: missing.length })
                  : t("exams.sheet.ready")}
            </p>
          )}
          {save.error && (
            <Notice kind="error">
              <p>{errorText(save.error)}</p>
              {save.error.code !== "some_kept" && <p>{t("attendance.kept")}</p>}
            </Notice>
          )}
          <div className="actions">
            {editable && (
              <Button kind="primary" isPending={save.pending} isDisabled={!changed.length || unreadable} onPress={() => void save.run()}>
                {t("exams.sheet.save")}
              </Button>
            )}
            {may("submit") && (
              <Button isDisabled={unreadable || missing.length > 0} onPress={() => setAsking("submit")}>
                {t("exams.sheet.submit")}
              </Button>
            )}
            {may("return") && <Button onPress={() => setAsking("return")}>{t("exams.sheet.return")}</Button>}
          </div>
        </div>
      )}
      {asking === "submit" && (
        <ConfirmDialog
          title={t("exams.sheet.submit")}
          action={t("exams.sheet.submit")}
          pending={submit.pending}
          error={submit.error}
          onConfirm={() => void submit.run()}
          onClose={() => setAsking(null)}
        >
          <p>{t("exams.sheet.submitHint")}</p>
          {submit.error?.fields.students && <p>{t("exams.sheet.missingNames", { names: submit.error.fields.students })}</p>}
          {others && others !== "0" && <p>{t("exams.sheet.missingOthers", { number: others })}</p>}
        </ConfirmDialog>
      )}
      {asking === "return" && (
        <ConfirmDialog
          title={t("exams.sheet.return")}
          action={t("exams.sheet.return")}
          askReason
          pending={giveBack.pending}
          error={giveBack.error}
          onConfirm={(note) => void giveBack.run(note)}
          onClose={() => setAsking(null)}
        >
          <p>{t("exams.sheet.returnHint")}</p>
        </ConfirmDialog>
      )}
    </>
  );
}

/** Asks before the browser throws unsaved marks away. */
export function useWarning(unsaved: boolean) {
  useEffect(() => {
    if (!unsaved) return;
    const ask = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", ask);
    return () => window.removeEventListener("beforeunload", ask);
  }, [unsaved]);
}

/** A student who was not in the section on the last day of the exam, but wrote it. */
function Others({ where, sheet }: { where: Where; sheet: MarkSheet }) {
  const section = useSectionOf(where.section_id);
  return section.data ? <AddStudent where={where} sheet={sheet} section={section.data} /> : null;
}

function AddStudent({ where, sheet, section }: { where: Where; sheet: MarkSheet; section: Parameters<typeof useSectionRights>[0] }) {
  const { t } = useTranslation();
  const may = useSectionRights(section);
  const placeText = usePlaceText();
  const [open, setOpen] = useState(false);
  const [chosen, setChosen] = useState<StudentSummary | null>(null);
  const { rows, search, clear } = useFind();
  const close = () => {
    setOpen(false);
    setChosen(null);
    clear();
  };
  const save = useAction(
    (reason: string) =>
      send(
        api.POST("/exams/{exam_id}/extra-students", {
          params: { path: { exam_id: where.exam_id } },
          body: { student_id: chosen?.id ?? "", section_id: where.section_id, reason },
        }),
      ),
    { refresh: [EXAMS], success: t("exams.sheet.added"), onDone: close },
  );
  if (!may("mark.enter_all") || !sheet.can.includes("enter")) return null;
  return (
    <>
      <div>
        <Button kind="quiet" onPress={() => setOpen(true)}>
          {t("exams.sheet.add")}
        </Button>
      </div>
      {open && (
        <Dialog title={t("exams.sheet.add")} onClose={close}>
          <p>{t("exams.sheet.addHint")}</p>
          {chosen ? (
            <Form error={save.error} onSubmit={(v) => void save.run(v.reason ?? "")}>
              <p>
                <strong>{chosen.full_name}</strong>, {placeText(chosen.place)}
              </p>
              <TextField name="reason" label={t("common.reason")} isRequired minLength={3} maxLength={500} autoFocus />
              <div className="actions">
                <Button type="submit" kind="primary" isPending={save.pending}>
                  {t("exams.sheet.addNow")}
                </Button>
                <Button onPress={() => setChosen(null)}>{t("common.back")}</Button>
              </div>
            </Form>
          ) : (
            <>
              <Form error={search.error} onSubmit={(v) => void search.run((v.text ?? "").trim())}>
                <TextField name="text" type="search" label={t("students.find")} isRequired minLength={2} autoFocus />
                <div className="actions">
                  <Button type="submit" kind="primary" isPending={search.pending}>
                    {t("common.search")}
                  </Button>
                  <Button onPress={close}>{t("common.cancel")}</Button>
                </div>
              </Form>
              {rows?.length === 0 && <EmptyState>{t("students.none")}</EmptyState>}
              <ul className="plain">
                {rows?.map((s) => (
                  <li key={s.id}>
                    <span>
                      {s.full_name}
                      <span className="hint">{[s.admission_number, placeText(s.place)].join(", ")}</span>
                    </span>
                    <Button aria-label={t("exams.sheet.chooseNamed", { name: s.full_name })} onPress={() => setChosen(s)}>
                      {t("exams.sheet.choose")}
                    </Button>
                  </li>
                ))}
              </ul>
            </>
          )}
        </Dialog>
      )}
    </>
  );
}

function History({ where, version }: { where: Where; version: number }) {
  const { t } = useTranslation();
  const dates = useDates();
  const url = "/exams/{exam_id}/sections/{section_id}/subjects/{class_subject_id}/marks/changes";
  const query = useExamData(["changes", ...key(where), version], () => send(api.GET(url, { params: { path: where } })));
  if (!query.data?.length) return null;
  return (
    <Section title={t("exams.sheet.changes")}>
      <details>
        <summary>{t("exams.sheet.showChanges", { count: query.data.length })}</summary>
        <ul className="plain">
          {query.data.map((c, i) => (
            <li key={i}>
              <span>
                {c.student_name
                  ? t("exams.sheet.change", {
                      name: c.student_name,
                      part: c.part,
                      before: c.old ?? t("audit.empty"),
                      after: c.new ?? t("audit.empty"),
                    })
                  : t(`exams.sheet.actions.${c.action}`)}
                {c.note && <span className="hint">{c.note}</span>}
              </span>
              <span className="hint">
                {c.by}, {dates.long(c.at)}
              </span>
            </li>
          ))}
        </ul>
      </details>
    </Section>
  );
}
