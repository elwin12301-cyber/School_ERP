import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, type OwnTeaching, send } from "../../api/client";
import { today, useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Section } from "../../components";
import { useAcademic } from "./data";

/** The signed-in person's own sections and subjects. Not shown to people who teach nothing. */
export function MyTeaching() {
  const { t } = useTranslation();
  const dates = useDates();
  const { canAnywhere } = usePermissions();
  const work = useAcademic(["mine"], () => send(api.GET("/me/teaching")));
  if (!work.data?.length) return null;
  const several = new Set(work.data.map((w) => w.campus_name)).size > 1;
  const name = (w: OwnTeaching) =>
    w.section_name ? t("academics.classAndSection", { name: w.class_name, section: w.section_name }) : w.class_name;
  return (
    <Section title={t("academics.myTeaching")}>
      <ul className="plain">
        {work.data.map((w) => (
          <li key={`${w.section_id} ${w.subject_name} ${w.starts_on}`}>
            <span>
              {canAnywhere("academic.view") ? <Link to={`/academics/sections/${w.section_id}`}>{name(w)}</Link> : name(w)}
              {several && <span className="hint">{w.campus_name}</span>}
            </span>
            <span>
              {w.subject_name ?? t("academics.classTeacher")}
              {w.starts_on > today() && (
                <span className="hint">{t("academics.from", { date: dates.date(w.starts_on) })}</span>
              )}
              {w.ends_on && <span className="hint">{t("academics.until", { date: dates.date(w.ends_on) })}</span>}
            </span>
          </li>
        ))}
      </ul>
    </Section>
  );
}
