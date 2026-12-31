import { useState } from "react";
import { useTranslation } from "react-i18next";

import {
  type AcademicYear,
  api,
  type ApiError,
  type AttendanceSettings,
  type CalendarDay,
  type School,
  type SchoolDays as Days,
  send,
} from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  CheckField,
  Dialog,
  EmptyState,
  FieldGroup,
  Form,
  LinkButton,
  Loading,
  Notice,
  Page,
  Section,
  SelectField,
  Status,
  TextField,
} from "../../components";
import { Loaded, useClasses, usualYear, useYears } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { ATTENDANCE, useAttendanceSettings, useSchoolDays } from "./data";

export function SchoolDaysPage() {
  const { t } = useTranslation();
  const found = useStudentSchools("attendance.view");
  const years = useYears(found.school?.id);
  const [chosen, setChosen] = useState("");
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  const school = found.school;
  return (
    <Page title={t("attendance.schoolDays")} actions={<LinkButton to="/attendance">{t("attendance.back")}</LinkButton>}>
      <SchoolChoice found={found} />
      <Loaded query={years}>
        {(list) => {
          const year = list.find((y) => y.id === chosen) ?? usualYear(list);
          if (!year) return <EmptyState>{t("students.import.noYear")}</EmptyState>;
          return (
            <>
              <SelectField
                label={t("academics.year")}
                value={year.id}
                onChange={(e) => setChosen(e.target.value)}
                options={list.map((y) => ({ value: y.id, label: y.name }))}
              />
              <Year key={year.id} school={school} year={year} />
            </>
          );
        }}
      </Loaded>
      <Rules school={school} />
    </Page>
  );
}

/** The number of affected registers is confirmed by saving again after seeing it. */
function useAffected(error: ApiError | null) {
  const { t } = useTranslation();
  const count = error?.code === "registers_affected" ? Number(error.fields.registers) : 0;
  const notice = count > 0 ? <Notice>{t("attendance.affected", { count })}</Notice> : null;
  return { count, notice };
}

function Year({ school, year }: { school: School; year: AcademicYear }) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const query = useSchoolDays(year.id);
  const changes = can("attendance.settings", school.id) && year.status !== "closed" && school.status === "active";
  return (
    <Loaded query={query}>
      {(days) => (
        <>
          {days.version === 0 && changes && <Notice>{t("attendance.setFirst")}</Notice>}
          <Weekly key={days.version} days={days} changes={changes} />
          <Calendar school={school} year={year} days={days} changes={changes} />
        </>
      )}
    </Loaded>
  );
}

const WEEKDAYS = [1, 2, 3, 4, 5, 6, 7];
const WEEKS = [1, 2, 3, 4, 5];

export function useWeekday() {
  const { i18n } = useTranslation();
  const format = new Intl.DateTimeFormat(i18n.language, { weekday: "long", timeZone: "UTC" });
  // 1 January 2024 was a Monday.
  return (day: number) => format.format(new Date(Date.UTC(2024, 0, day)));
}

function Weekly({ days, changes }: { days: Days; changes: boolean }) {
  const { t } = useTranslation();
  const weekday = useWeekday();
  const [off, setOff] = useState(new Map(days.weekly_off.map((w) => [w.weekday, w.weeks])));
  const save = useAction(
    (affected_registers: number) =>
      send(
        api.PUT("/academic-years/{year_id}/weekly-days-off", {
          params: { path: { year_id: days.year_id } },
          body: {
            version: days.version,
            affected_registers,
            weekly_off: [...off].map(([day, weeks]) => ({ weekday: day, weeks })),
          },
        }),
      ),
    { refresh: [ATTENDANCE], success: t("attendance.daysSaved") },
  );
  const affected = useAffected(save.error);
  const change = (day: number, weeks: number[] | null) => {
    const next = new Map(off);
    if (weeks) next.set(day, weeks);
    else next.delete(day);
    setOff(next);
  };
  const text = (weeks: number[]) =>
    weeks.length ? t("attendance.weeksNamed", { weeks: weeks.join(", ") }) : t("attendance.everyWeek");
  if (!changes) {
    return (
      <Section title={t("attendance.weekly")}>
        <p>
          {[...off].map(([day, weeks]) => `${weekday(day)} (${text(weeks)})`).join(", ") || t("attendance.noWeekly")}
        </p>
      </Section>
    );
  }
  return (
    <Section title={t("attendance.weekly")}>
      <Form error={affected.count ? null : save.error} onSubmit={() => void save.run(affected.count)}>
        {WEEKDAYS.map((day) => {
          const weeks = off.get(day);
          return (
            <div key={day} className="weekday">
              <CheckField label={weekday(day)} isSelected={!!weeks} onChange={(on) => change(day, on ? [] : null)} />
              {weeks && (
                <fieldset className="weeks">
                  <legend className="hidden">{t("attendance.weeksOf", { day: weekday(day) })}</legend>
                  <span className="hint">{text(weeks)}</span>
                  {WEEKS.map((n) => (
                    <CheckField
                      key={n}
                      label={t("attendance.week", { number: n })}
                      isSelected={weeks.includes(n)}
                      onChange={(on) => change(day, on ? [...weeks, n].sort() : weeks.filter((w) => w !== n))}
                    />
                  ))}
                </fieldset>
              )}
            </div>
          );
        })}
        <p className="hint">{t("attendance.weeksHint")}</p>
        {affected.notice}
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("attendance.saveWeekly")}
          </Button>
        </div>
      </Form>
    </Section>
  );
}

type CalendarProps = { school: School; year: AcademicYear; days: Days; changes: boolean };

function Calendar({ school, year, days, changes }: CalendarProps) {
  const { t } = useTranslation();
  const dates = useDates();
  const [editing, setEditing] = useState<CalendarDay | "new" | null>(null);
  const classes = useClasses(school.id).data ?? [];
  const where = (d: CalendarDay) =>
    [
      d.campus_id && school.campuses.find((c) => c.id === d.campus_id)?.name,
      d.class_ids.length > 0 && classes.filter((c) => d.class_ids.includes(c.id)).map((c) => c.name).join(", "),
    ]
      .filter(Boolean)
      .join(", ");
  return (
    <Section title={t("attendance.holidays")}>
      {!days.days.length && <EmptyState>{t("attendance.noHolidays")}</EmptyState>}
      <ul className="plain">
        {days.days.map((d) => (
          <li key={d.id}>
            <span>
              {d.name} {d.kind === "working_day" && <Status value="working_day" />}
              <span className="hint">{[dates.range(d.starts_on, d.ends_on), where(d)].filter(Boolean).join(", ")}</span>
            </span>
            {changes && (
              <Button aria-label={t("academics.editNamed", { name: d.name })} onPress={() => setEditing(d)}>
                {t("common.edit")}
              </Button>
            )}
          </li>
        ))}
      </ul>
      {changes && (
        <div>
          <Button onPress={() => setEditing("new")}>{t("attendance.addDay")}</Button>
        </div>
      )}
      {editing && (
        <EditDay
          school={school}
          year={year}
          classes={classes}
          day={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
        />
      )}
    </Section>
  );
}

type EditProps = {
  school: School;
  year: AcademicYear;
  classes: { id: string; name: string }[];
  day: CalendarDay | null;
  onClose: () => void;
};

function EditDay({ school, year, classes, day, onClose }: EditProps) {
  const { t } = useTranslation();
  const [limited, setLimited] = useState<readonly string[]>(day?.class_ids ?? []);
  const options = { refresh: [ATTENDANCE], success: t("attendance.daysSaved"), onDone: onClose };
  const save = useAction(async (v: Record<string, string>, affected_registers: number) => {
    const body = {
      name: v.name ?? "",
      starts_on: v.starts_on ?? "",
      ends_on: v.ends_on || (v.starts_on ?? ""),
      campus_id: v.campus_id || null,
      class_ids: [...limited],
      affected_registers,
    };
    if (day) {
      const params = { path: { day_id: day.id } };
      await send(api.PATCH("/calendar-days/{day_id}", { params, body: { ...body, version: day.version } }));
    } else {
      const params = { path: { year_id: year.id } };
      await send(api.POST("/academic-years/{year_id}/calendar-days", { params, body: { ...body, kind: v.kind as "holiday" } }));
    }
  }, options);
  const remove = useAction(
    (affected_registers: number) =>
      send(
        api.DELETE("/calendar-days/{day_id}", {
          params: { path: { day_id: day?.id ?? "" }, query: { affected_registers } },
        }),
      ),
    options,
  );
  const saving = useAffected(save.error);
  const removing = useAffected(remove.error);
  return (
    <Dialog title={t(day ? "attendance.editDay" : "attendance.addDay")} onClose={onClose}>
      <Form
        error={saving.count || removing.count ? null : (save.error ?? remove.error)}
        onSubmit={(v) => void save.run(v, saving.count)}
      >
        {!day && (
          <SelectField
            name="kind"
            label={t("attendance.dayKind")}
            options={(["holiday", "working_day"] as const).map((k) => ({ value: k, label: t(`status.${k}`) }))}
          />
        )}
        <TextField name="name" label={t("attendance.dayName")} defaultValue={day?.name} isRequired maxLength={200} autoFocus />
        <TextField name="starts_on" type="date" label={t("academics.firstDay")} defaultValue={day?.starts_on} isRequired />
        <TextField name="ends_on" type="date" label={t("academics.lastDay")} hint={t("attendance.oneDayHint")} defaultValue={day?.ends_on} />
        {school.campuses.length > 1 && (
          <SelectField
            name="campus_id"
            label={t("academics.campus")}
            defaultValue={day?.campus_id ?? ""}
            options={[{ value: "", label: t("attendance.allCampuses") }, ...school.campuses.map((c) => ({ value: c.id, label: c.name }))]}
          />
        )}
        <FieldGroup legend={t("attendance.onlyClasses")} errorName="class_ids" optional>
          {classes.map((c) => (
            <CheckField
              key={c.id}
              label={c.name}
              isSelected={limited.includes(c.id)}
              onChange={(on) => setLimited(on ? [...limited, c.id] : limited.filter((x) => x !== c.id))}
            />
          ))}
        </FieldGroup>
        {saving.notice ?? removing.notice}
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("attendance.saveDay")}
          </Button>
          {day && (
            <Button kind="quiet" isPending={remove.pending} onPress={() => void remove.run(removing.count)}>
              {t("common.remove")}
            </Button>
          )}
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function Rules({ school }: { school: School }) {
  const { can } = usePermissions();
  const query = useAttendanceSettings(school.id);
  if (!can("attendance.settings", school.id)) return null;
  return <Loaded query={query}>{(now) => <RulesForm key={now.version} now={now} />}</Loaded>;
}

function RulesForm({ now }: { now: AttendanceSettings }) {
  const { t } = useTranslation();
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.PATCH("/schools/{school_id}/attendance-settings", {
          params: { path: { school_id: now.school_id } },
          body: {
            version: now.version,
            edit_days: Number(v.edit_days),
            low_percentage: v.low_percentage ? Number(v.low_percentage) : null,
          },
        }),
      ),
    { refresh: [ATTENDANCE], success: t("attendance.rulesSaved") },
  );
  return (
    <Section title={t("attendance.rules")}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <SelectField
          name="edit_days"
          label={t("attendance.editDays")}
          defaultValue={now.edit_days}
          options={[0, 1, 2, 3, 4, 5, 6, 7].map((n) => ({
            value: String(n),
            label: n ? t("attendance.daysLater", { count: n }) : t("attendance.sameDay"),
          }))}
        />
        <TextField
          name="low_percentage"
          label={t("attendance.lowLimit")}
          hint={t("attendance.lowLimitHint")}
          inputMode="numeric"
          pattern="[0-9]*"
          maxLength={3}
          defaultValue={now.low_percentage?.toString() ?? ""}
        />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("attendance.saveRules")}
          </Button>
        </div>
      </Form>
    </Section>
  );
}
