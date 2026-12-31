import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router";

import { api, type SchoolSection, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { today, useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, EmptyState, LinkButton, Notice, Page, TextField } from "../../components";
import { Loaded, useYear } from "../academics/data";
import { saveFile, useSectionName } from "../students/data";
import { useAttendance, useSectionOf, useShare } from "./data";

export function MonthPage() {
  const { id = "", month = today().slice(0, 7) } = useParams();
  return <Loaded query={useSectionOf(id)}>{(section) => <Month section={section} month={month} />}</Loaded>;
}

function Month({ section, month }: { section: SchoolSection; month: string }) {
  const { t, i18n } = useTranslation();
  const dates = useDates();
  const navigate = useNavigate();
  const share = useShare();
  const { can } = usePermissions();
  const school = useYear(section.year_id).data?.school_id;
  const name = useSectionName()({ class_name: section.class_name, section_name: section.name });
  const params = { path: { section_id: section.id }, query: { month } };
  const query = useAttendance(["month", section.id, month], () =>
    send(api.GET("/sections/{section_id}/attendance-month", { params })),
  );
  const download = useAction(
    async () => {
      const data = await send(api.GET("/sections/{section_id}/attendance-month/file", { params, parseAs: "blob" }));
      saveFile(data as unknown as Blob, `attendance-${month}.xlsx`);
    },
    { success: t("attendance.downloaded") },
  );
  const letter = new Intl.DateTimeFormat(i18n.language, { weekday: "narrow", timeZone: "UTC" });
  return (
    <Page
      title={t("attendance.monthOf", { section: name })}
      actions={<LinkButton to={`/attendance/sections/${section.id}/${today()}`}>{t("attendance.toRegister")}</LinkButton>}
    >
      <div className="filters">
        <TextField
          type="month"
          label={t("attendance.monthName")}
          value={month}
          isRequired
          onChange={(value) => /^\d{4}-\d{2}$/.test(value) && void navigate(`/attendance/sections/${section.id}/month/${value}`)}
        />
        {school && can("attendance.export", school, section.campus_id) && (
          <Button isPending={download.pending} onPress={() => void download.run()}>
            {t("students.export.action")}
          </Button>
        )}
      </div>
      <Loaded query={query}>
        {(found) =>
          found.students.length ? (
            <>
              <p className="hint">{t("attendance.legend")}</p>
              {/* Wide by nature, so it scrolls inside its own frame and can be reached by keyboard. */}
              <div className="wide-table" tabIndex={0} role="region" aria-label={t("attendance.monthOf", { section: name })}>
                <table>
                  <thead>
                    <tr>
                      <th scope="col">{t("students.name")}</th>
                      <th scope="col">{t("attendance.attended")}</th>
                      {found.days.map((d) => (
                        <th key={d.on} scope="col" className={d.day === "school_day" ? undefined : "off"} aria-label={dates.date(d.on)}>
                          {letter.format(new Date(d.on))}
                          <br />
                          {Number(d.on.slice(8))}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {found.students.map((s) => (
                      <tr key={s.student_id}>
                        <th scope="row">
                          <Link to={`/students/${s.student_id}`}>{s.full_name}</Link>
                        </th>
                        <td>{share(s)}</td>
                        {found.days.map((d, i) => {
                          const mark = s.marks[i];
                          return (
                            <td key={d.on} className={d.day === "school_day" ? (mark ?? undefined) : "off"}>
                              {mark && <abbr title={t(`attendance.statuses.${mark}`)}>{t(`attendance.letters.${mark}`)}</abbr>}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Notice>{t("attendance.definition")}</Notice>
            </>
          ) : (
            <EmptyState>{t("students.emptySection")}</EmptyState>
          )
        }
      </Loaded>
    </Page>
  );
}
