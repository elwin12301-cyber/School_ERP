import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type StaffDayList, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import {
  Button,
  CheckField,
  Form,
  LinkButton,
  Loading,
  Notice,
  Page,
  Section,
  SelectField,
  TextField,
} from "../../components";
import { Loaded } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { HR, useHrData } from "./data";
import { MonthTable } from "./MonthTable";

const STATES = ["present", "absent", "half", "late"] as const;
type State = (typeof STATES)[number];

const localToday = () => new Date().toLocaleDateString("en-CA");

/** The day, the month and changes asked to closed months (Story 3). */
export function AttendancePage() {
  const { t } = useTranslation();
  const found = useStudentSchools("hr.attendance");
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page
      title={t("staffing.attendance.title")}
      actions={<LinkButton to={`/staff-records?school=${found.school.id}`}>{t("staffing.staff.back")}</LinkButton>}
    >
      <SchoolChoice found={found} />
      <School key={found.school.id} schoolId={found.school.id} campuses={found.campuses} />
    </Page>
  );
}

function School({ schoolId, campuses }: { schoolId: string; campuses: { id: string; name: string }[] }) {
  const { t } = useTranslation();
  const [campus, setCampus] = useState(campuses[0]?.id ?? "");
  return (
    <>
      {campuses.length > 1 && (
        <SelectField
          label={t("staffing.staff.campus")}
          value={campus}
          onChange={(e) => setCampus(e.target.value)}
          options={campuses.map((c) => ({ value: c.id, label: c.name }))}
        />
      )}
      {campus && (
        <>
          <Day key={`day-${campus}`} schoolId={schoolId} campusId={campus} />
          <Month key={`month-${campus}`} schoolId={schoolId} campusId={campus} />
        </>
      )}
      <Changes schoolId={schoolId} />
    </>
  );
}

function Day({ schoolId, campusId }: { schoolId: string; campusId: string }) {
  const { t } = useTranslation();
  const [on, setOn] = useState(localToday);
  const path = { params: { path: { school_id: schoolId, on }, query: { campus_id: campusId } } };
  const day = useHrData(["day", schoolId, campusId, on], () => send(api.GET("/hr/schools/{school_id}/days/{on}", path)), on !== "");
  return (
    <Section title={t("staffing.attendance.day")}>
      <TextField type="date" label={t("staffing.leave.on")} value={on} onChange={setOn} isRequired />
      {on && (
        <Loaded query={day}>
          {(list) => <Register key={`${on}-${day.dataUpdatedAt}`} schoolId={schoolId} campusId={campusId} list={list} />}
        </Loaded>
      )}
    </Section>
  );
}

function Register({ schoolId, campusId, list }: { schoolId: string; campusId: string; list: StaffDayList }) {
  const { t } = useTranslation();
  // People who are at work are assumed present until someone says otherwise.
  const start = (line: StaffDayList["items"][number]): State | "" => (line.status as State | null) ?? (line.day_off || line.on_leave ? "" : "present");
  const [marks, setMarks] = useState<Record<string, State | "">>(() => Object.fromEntries(list.items.map((l) => [l.staff_id, start(l)])));
  const corrected = list.items.some((l) => l.status && marks[l.staff_id] !== l.status);
  const save = useAction(
    (reason: string) =>
      send(
        api.PUT("/hr/schools/{school_id}/days/{on}", {
          params: { path: { school_id: schoolId, on: list.on }, query: { campus_id: campusId } },
          body: {
            entries: list.items
              .filter((l) => marks[l.staff_id])
              .map((l) => ({ staff_id: l.staff_id, status: marks[l.staff_id] as State, version: l.version })),
            ...(reason && { reason }),
          },
        }),
      ),
    { refresh: [HR], success: t("staffing.attendance.saved") },
  );
  if (!list.items.length) return <p>{t("staffing.staff.none")}</p>;
  const hint = (l: StaffDayList["items"][number]) =>
    l.on_leave ? t("staffing.attendance.onLeave") : l.day_off ? t("staffing.attendance.dayOff") : l.designation;
  return (
    <Form error={save.error} onSubmit={({ reason = "" }) => void save.run(reason)}>
      {list.closed && <Notice>{t("staffing.attendance.closed")}</Notice>}
      <ul className="plain">
        {list.items.map((l) => (
          <li key={l.staff_id}>
            <span>
              {l.full_name}
              <span className="hint"> {hint(l)}</span>
            </span>
            <select
              aria-label={t("staffing.attendance.statusOf", { name: l.full_name })}
              value={marks[l.staff_id]}
              disabled={list.closed}
              onChange={(e) => setMarks({ ...marks, [l.staff_id]: e.target.value as State })}
            >
              <option value="">{t("staffing.attendance.notRecorded")}</option>
              {STATES.map((s) => (
                <option key={s} value={s}>
                  {t(`staffing.attendance.states.${s}`)}
                </option>
              ))}
            </select>
          </li>
        ))}
      </ul>
      {corrected && <TextField name="reason" label={t("common.reason")} isRequired minLength={3} maxLength={500} />}
      {!list.closed && (
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("common.save")}
          </Button>
        </div>
      )}
    </Form>
  );
}

function Month({ schoolId, campusId }: { schoolId: string; campusId: string }) {
  const { t } = useTranslation();
  const [month, setMonth] = useState(() => localToday().slice(0, 7));
  const [anyway, setAnyway] = useState(false);
  const path = { params: { path: { school_id: schoolId, month }, query: { campus_id: campusId } } };
  const found = useHrData(
    ["month", schoolId, campusId, month],
    () => send(api.GET("/hr/schools/{school_id}/months/{month}", path)),
    month !== "",
  );
  const close = useAction(
    () => send(api.POST("/hr/schools/{school_id}/months/{month}", { ...path, body: { confirm_missing: anyway } })),
    { refresh: [HR], success: t("staffing.attendance.monthClosed") },
  );
  return (
    <Section title={t("staffing.attendance.month")}>
      <TextField type="month" label={t("staffing.attendance.month")} value={month} onChange={setMonth} isRequired />
      {month && (
        <Loaded query={found}>
          {(now) => (
            <>
              <MonthTable month={now} asks={now.closed} />
              {now.closed ? (
                <Notice>{t("staffing.attendance.closed")}</Notice>
              ) : (
                <Form error={close.error} onSubmit={() => void close.run()}>
                  {close.error?.code === "days_missing" && (
                    <CheckField label={t("staffing.attendance.closeAnyway")} isSelected={anyway} onChange={setAnyway} />
                  )}
                  <div className="actions">
                    <Button type="submit" isPending={close.pending}>
                      {t("staffing.attendance.close")}
                    </Button>
                  </div>
                </Form>
              )}
            </>
          )}
        </Loaded>
      )}
    </Section>
  );
}

function Changes({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const dates = useDates();
  const list = useHrData(["dayChanges", schoolId], () =>
    send(api.GET("/hr/schools/{school_id}/day-changes", { params: { path: { school_id: schoolId } } })),
  );
  const decide = useAction(
    (id: string, approve: boolean) =>
      send(api.POST("/hr/day-changes/{change_id}", { params: { path: { change_id: id } }, body: { approve } })),
    { refresh: [HR], success: t("staffing.leave.decided") },
  );
  const waiting = (list.data?.items ?? []).filter((c) => c.approved === null);
  if (!waiting.length) return null;
  return (
    <Section title={t("staffing.attendance.changes")}>
      {decide.error && <Notice kind="error">{decide.error.message}</Notice>}
      <ul className="plain">
        {waiting.map((c) => (
          <li key={c.id}>
            <span>
              {c.full_name}, {dates.date(c.on)}: {t(`staffing.attendance.states.${c.new}`)}. {c.reason}
            </span>
            <span className="actions">
              <Button aria-label={t("staffing.attendance.approveOf", { name: c.full_name })} onPress={() => void decide.run(c.id, true)}>
                {t("staffing.leave.approve")}
              </Button>
              <Button aria-label={t("staffing.attendance.refuseOf", { name: c.full_name })} onPress={() => void decide.run(c.id, false)}>
                {t("staffing.leave.refuse")}
              </Button>
            </span>
          </li>
        ))}
      </ul>
    </Section>
  );
}
