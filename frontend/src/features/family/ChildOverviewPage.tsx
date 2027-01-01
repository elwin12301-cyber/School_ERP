import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, type FamilyChild, send } from "../../api/client";
import { useDates } from "../../app/dates";
import { Details, Notice, Status } from "../../components";
import { Loaded } from "../academics/data";
import { useMoney } from "../fees/data";
import { ChildPage, useFamilyData, WithChild } from "./data";

/** What a parent asks first: is my child at school, and is there anything to do? */
export function ChildOverviewPage() {
  return <WithChild>{(child) => <Overview key={child.student_id} child={child} />}</WithChild>;
}

function Overview({ child }: { child: FamilyChild }) {
  const { t, i18n } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const at = `/family/${child.student_id}`;
  const percent = new Intl.NumberFormat(i18n.language, { maximumFractionDigits: 1 });
  const query = useFamilyData(["child", child.student_id], () =>
    send(api.GET("/family/children/{student_id}", { params: { path: { student_id: child.student_id } } })),
  );
  return (
    <ChildPage child={child} title={child.full_name}>
      {child.access_until && <Notice>{t("family.until", { date: dates.date(child.access_until) })}</Notice>}
      <div className="person wide">
        {child.photo && <img className="photo large" src={`/api/v1/family/children/${child.student_id}/photo`} alt="" />}
        <Loaded query={query}>
          {(o) => (
            <Details
              items={[
                [t("family.today"), o.today ? <Status value={o.today} /> : t("family.notYet")],
                [
                  t("family.attendance.title"),
                  <Link to={`${at}/attendance`}>
                    {o.attendance_percent === null ? t("attendance.noDays") : t("family.percent", { percent: percent.format(o.attendance_percent) })}
                  </Link>,
                ],
                ...(o.due === null
                  ? []
                  : ([
                      [
                        t("family.fees.title"),
                        <Link to={`${at}/fees`}>
                          {!o.due
                            ? t("fees.nothingDue")
                            : o.overdue
                              ? t("family.fees.openLate", { amount: money(o.due), overdue: money(o.overdue) })
                              : t("family.fees.open", { amount: money(o.due) })}
                        </Link>,
                      ],
                    ] as [string, React.ReactNode][])),
                [
                  t("family.newest"),
                  o.newest_result ? (
                    <Link to={`${at}/results/${o.newest_result.report_card_id}`}>
                      {[o.newest_result.period_name, o.newest_result.year_name].filter((x, i, all) => all.indexOf(x) === i).join(", ")}
                    </Link>
                  ) : (
                    t("family.results.none")
                  ),
                ],
                [
                  t("family.nextPaper"),
                  o.next_paper ? (
                    <Link to={`${at}/exams`}>
                      {t("family.paperOn", { subject: o.next_paper.subject_name, date: dates.date(o.next_paper.on), time: o.next_paper.starts_at })}
                    </Link>
                  ) : (
                    t("family.exams.none")
                  ),
                ],
                ...(o.leave_waiting
                  ? ([[t("family.leave.title"), <Link to={`${at}/leave`}>{t("family.leave.waiting", { count: o.leave_waiting })}</Link>]] as [string, React.ReactNode][])
                  : []),
              ]}
            />
          )}
        </Loaded>
      </div>
    </ChildPage>
  );
}
