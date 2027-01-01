import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type FamilyAttendance, type FamilyChild, send } from "../../api/client";
import { today, useDates } from "../../app/dates";
import { Button, Details, EmptyState, Notice } from "../../components";
import { Loaded } from "../academics/data";
import { useShare } from "../attendance/data";
import { ChildPage, useFamilyData, WithChild } from "./data";

/** "2027-01" some months later. */
const moved = (month: string, by: number) => {
  const date = new Date(`${month}-01T00:00:00Z`);
  date.setUTCMonth(date.getUTCMonth() + by);
  return date.toISOString().slice(0, 7);
};

export function AttendancePage() {
  return <WithChild>{(child) => <Attendance key={child.student_id} child={child} />}</WithChild>;
}

function Attendance({ child }: { child: FamilyChild }) {
  const { t, i18n } = useTranslation();
  const now = today().slice(0, 7);
  const [month, setMonth] = useState(now);
  const named = new Intl.DateTimeFormat(i18n.language, { month: "long", year: "numeric", timeZone: "UTC" });
  const query = useFamilyData(["attendance", child.student_id, month], () =>
    send(
      api.GET("/family/children/{student_id}/attendance", {
        params: { path: { student_id: child.student_id }, query: { month } },
      }),
    ),
  );
  return (
    <ChildPage child={child} title={t("family.attendance.title")}>
      <div className="month-choice">
        <Button aria-label={t("family.attendance.before")} onPress={() => setMonth(moved(month, -1))}>
          {t("family.attendance.earlier")}
        </Button>
        <h2 aria-live="polite">{named.format(new Date(`${month}-01`))}</h2>
        <Button aria-label={t("family.attendance.after")} isDisabled={month >= now} onPress={() => setMonth(moved(month, 1))}>
          {t("family.attendance.later")}
        </Button>
      </div>
      <Loaded query={query}>{(found) => <Month found={found} />}</Loaded>
    </ChildPage>
  );
}

function Month({ found }: { found: FamilyAttendance }) {
  const { t, i18n } = useTranslation();
  const dates = useDates();
  const share = useShare();
  const weekday = new Intl.DateTimeFormat(i18n.language, { weekday: "short", timeZone: "UTC" });
  const first = new Date(`${found.month}-01`).getUTCDay();
  // 2 January 2000 was a Sunday.
  const names = [...Array(7).keys()].map((i) => weekday.format(new Date(Date.UTC(2000, 0, 2 + i))));
  const notable = found.days.filter((d) => ["absent", "late", "half_day", "leave"].includes(d.status));
  return (
    <>
      <Details items={[[t("family.attendance.year"), share({ attended: found.attended, held: found.held, percentage: found.percent })]]} />
      {found.days.length ? (
        <>
          <ul className="calendar" aria-label={t("family.attendance.days")}>
            {names.map((name) => (
              <li key={name} aria-hidden className="calendar-head">
                {name}
              </li>
            ))}
            {found.days.map((d, i) => (
              <li
                key={d.on}
                className={`day ${d.status}`}
                style={i === 0 ? { gridColumnStart: ((first + Number(d.on.slice(8)) - 1) % 7) + 1 } : undefined}
              >
                <span aria-hidden>{Number(d.on.slice(8))}</span>
                <span className="hidden">{dates.date(d.on)}</span>
                <span className="day-status">{t(`family.attendance.statuses.${d.status}`)}</span>
              </li>
            ))}
          </ul>
          {notable.length > 0 && (
            <ul className="plain">
              {notable.map((d) => (
                <li key={d.on}>
                  <span>{dates.date(d.on)}</span>
                  <span>{t(`family.attendance.statuses.${d.status}`)}</span>
                </li>
              ))}
            </ul>
          )}
        </>
      ) : (
        <EmptyState>{t("family.attendance.none")}</EmptyState>
      )}
      <Notice>{t("attendance.definition")}</Notice>
    </>
  );
}
