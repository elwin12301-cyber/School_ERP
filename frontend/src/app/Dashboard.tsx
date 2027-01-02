import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, send } from "../api/client";
import { Icon, type IconName, iconFor } from "../components/Icon";
import { useMoney } from "../features/fees/data";
import { useStudentSchools } from "../features/students/data";
import { today } from "./dates";
import { usePermissions } from "./permissions";

/** Today's figures for whoever may see them. A figure that cannot be read is left out. */
export function Figures() {
  const { canAnywhere } = usePermissions();
  const attendance = canAnywhere("attendance.view");
  const fees = canAnywhere("fee.view");
  const library = canAnywhere("library.view");
  if (!attendance && !fees && !library) return null;
  return (
    <ul className="figures">
      {attendance && <Attendance />}
      {fees && <Fees />}
      {library && <Library />}
    </ul>
  );
}

function Figure({ tone, icon, to, label, value, note }: { tone: string; icon: IconName; to: string; label: string; value: string | number; note?: string }) {
  return (
    <li className={`figure ${tone}`}>
      <Link to={to}>
        <Icon name={icon} />
        <span className="figure-label">{label}</span>
        <strong>{value}</strong>
        {note && <span className="figure-note">{note}</span>}
      </Link>
    </li>
  );
}

function Attendance() {
  const { t } = useTranslation();
  const campus = useStudentSchools("attendance.view").campuses[0];
  const on = today();
  const { data } = useQuery({
    queryKey: ["dashboard", "attendance", campus?.id, on],
    queryFn: () => send(api.GET("/campuses/{campus_id}/attendance", { params: { path: { campus_id: campus?.id ?? "" }, query: { on } } })),
    enabled: !!campus,
  });
  if (!data) return null;
  const open = data.sections.filter((s) => s.day === "school_day");
  const marked = open.filter((s) => s.marked);
  const present = marked.reduce((sum, s) => sum + s.counts.present + s.counts.late + s.counts.half_day, 0);
  const absent = marked.reduce((sum, s) => sum + s.counts.absent, 0);
  return (
    <>
      <Figure tone="teal" icon="check" to="/attendance" label={t("overview.present")} value={present} note={t("overview.marked", { done: marked.length, total: open.length })} />
      <Figure tone="rose" icon="people" to="/attendance" label={t("overview.absent")} value={absent} />
    </>
  );
}

function Fees() {
  const { t } = useTranslation();
  const money = useMoney();
  const school = useStudentSchools("fee.view").school;
  const on = today();
  const { data } = useQuery({
    queryKey: ["dashboard", "fees", school?.id, on],
    queryFn: () => send(api.GET("/schools/{school_id}/fee-report", { params: { path: { school_id: school?.id ?? "" }, query: { from: on, to: on, group: "day" } } })),
    enabled: !!school,
  });
  if (!data) return null;
  return <Figure tone="amber" icon="rupee" to="/fees" label={t("overview.collected")} value={money(data.net).replace(/\.00$/, "")} />;
}

function Library() {
  const { t } = useTranslation();
  const campus = useStudentSchools("library.view").campuses[0];
  const on = today();
  const { data } = useQuery({
    queryKey: ["dashboard", "library", campus?.id, on],
    queryFn: () => send(api.GET("/library/campuses/{campus_id}/report", { params: { path: { campus_id: campus?.id ?? "" }, query: { from: on, to: on } } })),
    enabled: !!campus,
    retry: false, // a school without a library answers "not found"
  });
  if (!data) return null;
  return <Figure tone="violet" icon="book" to="/library/reports" label={t("overview.booksOut")} value={data.out} note={t("overview.booksOverdue", { total: data.overdue })} />;
}

const SHORTCUTS: [string, string, string][] = [
  ["students", "student.view", "teal"],
  ["attendance", "attendance.view", "sky"],
  ["fees", "fee.view", "amber"],
  ["exams", "exam.view", "violet"],
  ["applications", "admission.view", "rose"],
  ["staff-records", "hr.view", "sky"],
];

export function Shortcuts() {
  const { t } = useTranslation();
  const { canAnywhere } = usePermissions();
  const shown = SHORTCUTS.filter(([, code]) => canAnywhere(code));
  if (!shown.length) return null;
  return (
    <ul className="shortcuts">
      {shown.map(([path, , tone]) => (
        <li key={path} className={tone}>
          <Link to={`/${path}`}>
            <Icon name={iconFor(`/${path}`)} />
            {t("overview.open", { page: t(`nav.${path}`) })}
          </Link>
        </li>
      ))}
    </ul>
  );
}
