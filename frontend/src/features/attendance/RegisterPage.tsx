import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams } from "react-router";

import { api, ApiError, type Mark, type MarkStatus, type Register, type SchoolSection, send } from "../../api/client";
import { useAction, useErrorText } from "../../app/actions";
import { today, useDates } from "../../app/dates";
import { Button, EmptyState, Form, LinkButton, Notice, Page, Section, Status, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { Photo, useSectionName } from "../students/data";
import { ATTENDANCE, shift, STATUSES, useAttendance, useSectionOf } from "./data";

type Marks = Record<string, { status: MarkStatus; arrived_at: string | null }>;

export function RegisterPage() {
  const { id = "", on = today() } = useParams();
  return <Loaded query={useSectionOf(id)}>{(section) => <Day key={`${id} ${on}`} section={section} on={on} />}</Loaded>;
}

function Day({ section, on }: { section: SchoolSection; on: string }) {
  const { t } = useTranslation();
  const dates = useDates();
  const navigate = useNavigate();
  const name = useSectionName()({ class_name: section.class_name, section_name: section.name });
  const query = useAttendance(["register", section.id, on], () =>
    send(api.GET("/sections/{section_id}/attendance/{on}", { params: { path: { section_id: section.id, on } } })),
  );
  const path = (day: string) => `/attendance/sections/${section.id}/${day}`;
  return (
    <Page
      title={t("attendance.of", { section: name })}
      actions={
        <LinkButton to={`/attendance/sections/${section.id}/month/${on.slice(0, 7)}`}>{t("attendance.month")}</LinkButton>
      }
    >
      <nav className="actions" aria-label={t("attendance.dayChoice")}>
        <LinkButton to={path(shift(on, -1))}>{t("attendance.before")}</LinkButton>
        <TextField
          type="date"
          label={t("attendance.date")}
          value={on}
          isRequired
          onChange={(day) => day && void navigate(path(day))}
        />
        {on < today() && <LinkButton to={path(shift(on, 1))}>{t("attendance.after")}</LinkButton>}
      </nav>
      <Loaded query={query}>
        {(register) => (
          <>
            {register.day !== "school_day" ? (
              <Notice>
                {register.day_name
                  ? t("attendance.holidayNamed", { name: register.day_name })
                  : t(`attendance.noSchool.${register.day}`)}
              </Notice>
            ) : (
              register.marked_by &&
              register.marked_at && (
                <p>
                  <Status value="marked" />{" "}
                  {t(register.marked_later ? "attendance.markedLater" : "attendance.markedBy", {
                    name: register.marked_by,
                    date: dates.long(register.marked_at),
                  })}
                </p>
              )
            )}
            {register.students.length ? (
              <Students section={section} register={register} />
            ) : (
              <EmptyState>{t("students.emptySection")}</EmptyState>
            )}
            {register.marked && <History section={section} register={register} />}
          </>
        )}
      </Loaded>
    </Page>
  );
}

const shown = (students: Mark[]): Marks =>
  Object.fromEntries(
    students.map((s) => [s.student_id, { status: s.status ?? s.proposed, arrived_at: s.arrived_at }]),
  );

/** The marks stay here until the server confirms them. They are never stored on the device. */
function Students({ section, register }: { section: SchoolSection; register: Register }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const [marks, setMarks] = useState<Marks>(() => shown(register.students));
  const [from, setFrom] = useState(register);
  const [touched, setTouched] = useState(false);
  const editable = register.can !== "nothing";
  const incomplete = register.marked && register.students.some((s) => s.status === null);

  // Newer data replaces the screen only if nothing would be lost.
  if (register !== from && !touched) {
    setFrom(register);
    setMarks(shown(register.students));
  }
  const save = useAction(
    (reason: string) =>
      send(
        api.PUT("/sections/{section_id}/attendance/{on}", {
          params: { path: { section_id: section.id, on: register.on } },
          body: {
            version: from.version,
            reason: reason || null,
            marks: from.students.map((s) => {
              const mark = marks[s.student_id] ?? { status: "present" as const, arrived_at: null };
              return { student_id: s.student_id, ...mark, arrived_at: mark.status === "late" ? mark.arrived_at : null };
            }),
          },
        }),
      ),
    { refresh: [ATTENDANCE], success: t("attendance.saved"), onDone: () => setTouched(false) },
  );
  useWarning(touched);
  const stale = save.error?.code === "changed" || save.error?.code === "list_changed";
  const set = (id: string, change: Partial<Marks[string]>) => {
    setTouched(true);
    setMarks({ ...marks, [id]: { ...(marks[id] ?? { status: "present", arrived_at: null }), ...change } });
  };
  const count = (status: MarkStatus) => from.students.filter((s) => marks[s.student_id]?.status === status).length;
  return (
    <Form error={stale ? null : save.error} onSubmit={(v) => void save.run(v.reason ?? "")}>
      {incomplete && <Notice>{t("attendance.incomplete")}</Notice>}
      {!editable && register.day === "school_day" && register.on <= today() && (
        <Notice>{t(register.marked ? "attendance.locked" : "attendance.neverMarked")}</Notice>
      )}
      {register.on > today() && <Notice>{t("attendance.future")}</Notice>}
      {(editable || register.marked) && (
        <ul className="plain register">
          {from.students.map((s) => {
            const mark = marks[s.student_id];
            return (
              <li key={s.student_id}>
                <span className="person">
                  <Photo student={{ id: s.student_id, photo: s.photo, full_name: s.full_name }} />
                  <span>
                    {s.roll_number && `${s.roll_number}. `}
                    {s.full_name}
                    {s.corrected && <span className="hint">{t("attendance.corrected")}</span>}
                    {register.marked && s.status === null && <span className="hint">{t("status.notMarked")}</span>}
                  </span>
                </span>
                {editable ? (
                  <fieldset className="marks">
                    <legend className="hidden">{t("attendance.statusOf", { name: s.full_name })}</legend>
                    {STATUSES.map((status) => (
                      <label key={status} className={status}>
                        <input
                          type="radio"
                          name={`mark.${s.student_id}`}
                          checked={mark?.status === status}
                          onChange={() => set(s.student_id, { status })}
                        />
                        <span>{t(`attendance.statuses.${status}`)}</span>
                      </label>
                    ))}
                  </fieldset>
                ) : (
                  s.status && <Status value={s.status} />
                )}
                {editable && mark?.status === "late" && (
                  <TextField
                    type="time"
                    label={t("attendance.arrivedOf", { name: s.full_name })}
                    value={mark.arrived_at ?? ""}
                    onChange={(value) => set(s.student_id, { arrived_at: value || null })}
                  />
                )}
              </li>
            );
          })}
        </ul>
      )}
      {editable && (
        <div className="savebar">
          <p role="status">
            {STATUSES.map((s) => t("attendance.countOf", { status: t(`attendance.statuses.${s}`), count: count(s) })).join(", ")}
          </p>
          {register.needs_reason && (
            <TextField name="reason" label={t("common.reason")} hint={t("attendance.reasonHint")} isRequired minLength={3} maxLength={500} />
          )}
          {save.error && !stale && <p className="field-error">{t("attendance.kept")}</p>}
          {stale && save.error instanceof ApiError && (
            <Notice kind="error">
              <p>{errorText(save.error)}</p>
              <Button
                onPress={() => {
                  setTouched(false);
                  save.clear();
                  setFrom(register);
                  setMarks(shown(register.students));
                }}
              >
                {t("attendance.showNewer")}
              </Button>
            </Notice>
          )}
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t(register.marked ? "attendance.saveChanges" : "attendance.save")}
          </Button>
        </div>
      )}
    </Form>
  );
}

/** Asks before the browser throws unsaved marks away. */
function useWarning(unsaved: boolean) {
  const now = useRef(unsaved);
  useEffect(() => {
    now.current = unsaved;
  }, [unsaved]);
  useEffect(() => {
    const ask = (event: BeforeUnloadEvent) => now.current && event.preventDefault();
    window.addEventListener("beforeunload", ask);
    return () => window.removeEventListener("beforeunload", ask);
  }, []);
}

function History({ section, register }: { section: SchoolSection; register: Register }) {
  const { t } = useTranslation();
  const dates = useDates();
  const query = useAttendance(["changes", section.id, register.on, register.version], () =>
    send(
      api.GET("/sections/{section_id}/attendance/{on}/changes", {
        params: { path: { section_id: section.id, on: register.on } },
      }),
    ),
  );
  if (!query.data?.length) return null;
  const text = (status: MarkStatus | null) => (status ? t(`attendance.statuses.${status}`) : t("status.notMarked"));
  return (
    <Section title={t("attendance.changes")}>
      <ul className="plain">
        {query.data.map((c, i) => (
          <li key={i}>
            <span>
              {t("attendance.change", { name: c.full_name, before: text(c.before), after: text(c.after) })}
              {c.reason && <span className="hint">{c.reason}</span>}
            </span>
            <span className="hint">
              {c.by}, {dates.long(c.at)}
            </span>
          </li>
        ))}
      </ul>
    </Section>
  );
}
