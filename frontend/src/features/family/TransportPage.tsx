import { useTranslation } from "react-i18next";

import { api, type FamilyChild, send } from "../../api/client";
import { useDates } from "../../app/dates";
import { EmptyState, Section } from "../../components";
import { Loaded } from "../academics/data";
import { ChildPage, useFamilyData, WithChild } from "./data";

/** A child's route, stops, vehicle and crew, and the last two weeks of boarding (story 2). */
export function TransportPage() {
  return <WithChild>{(child) => <Transport child={child} />}</WithChild>;
}

function Transport({ child }: { child: FamilyChild }) {
  const { t } = useTranslation();
  const dates = useDates();
  const found = useFamilyData(["transport", child.student_id], () =>
    send(api.GET("/family/children/{student_id}/transport", { params: { path: { student_id: child.student_id } } })),
  );
  return (
    <ChildPage child={child} title={t("family.transport.title")}>
      <Loaded query={found}>
        {(now) =>
          now.using ? (
            <>
              <dl className="facts">
                <dt>{t("family.transport.route")}</dt>
                <dd>{now.route}</dd>
                {(["board", "leave"] as const).map((way) => {
                  const stop = now[way];
                  return (
                    stop && (
                      <div key={way}>
                        <dt>{t(`family.transport.${way}`)}</dt>
                        <dd>{[stop.stop, stop.at].filter(Boolean).join(", ")}</dd>
                      </div>
                    )
                  );
                })}
                {(["vehicle", "driver", "attendant"] as const).map(
                  (key) =>
                    now[key] && (
                      <div key={key}>
                        <dt>{t(`family.transport.${key}`)}</dt>
                        <dd>{now[key]}</dd>
                      </div>
                    ),
                )}
              </dl>
              <Section title={t("family.transport.record")}>
                {now.marks.length ? (
                  <ul className="lines">
                    {now.marks.map((m) => (
                      <li key={`${m.on}-${m.direction}`}>
                        {t("family.transport.mark", {
                          date: dates.date(m.on),
                          direction: t(`transport.directions.${m.direction}`),
                          mark: t(`transport.marks.${m.mark}`),
                        })}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <EmptyState>{t("family.transport.noRecord")}</EmptyState>
                )}
              </Section>
            </>
          ) : (
            <EmptyState>{t("family.transport.notUsing")}</EmptyState>
          )
        }
      </Loaded>
    </ChildPage>
  );
}
