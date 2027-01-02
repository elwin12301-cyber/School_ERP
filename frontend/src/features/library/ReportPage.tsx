import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send } from "../../api/client";
import { EmptyState, Section, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { useMoney } from "../fees/data";
import { today } from "../transport/data";
import { LibraryPlace, type Place, useLibrary } from "./data";

/** Figures and titles, never who borrowed (FR-016). */
export function LibraryReportPage() {
  return (
    <LibraryPlace title="library.report.title" code="library.view">
      {(place) => <Report place={place} />}
    </LibraryPlace>
  );
}

function Report({ place }: { place: Place }) {
  const { t } = useTranslation();
  const money = useMoney();
  const [from, setFrom] = useState(`${today().slice(0, 7)}-01`);
  const [to, setTo] = useState(today());
  const found = useLibrary(
    ["report", place.campusId, from, to],
    () => send(api.GET("/library/campuses/{campus_id}/report", { params: { path: { campus_id: place.campusId }, query: { from, to } } })),
    Boolean(from && to),
  );
  return (
    <>
      <TextField type="date" label={t("library.report.from")} value={from} onChange={setFrom} />
      <TextField type="date" label={t("library.report.to")} value={to} onChange={setTo} />
      <Loaded query={found}>
        {(r) => (
          <>
            <dl className="facts">
              {(["lent", "returned", "out", "overdue"] as const).map((k) => (
                <div key={k}>
                  <dt>{t(`library.report.${k}`)}</dt>
                  <dd>{r[k]}</dd>
                </div>
              ))}
              <div>
                <dt>{t("library.report.fines")}</dt>
                <dd>{money(r.fines_charged)}</dd>
              </div>
            </dl>
            {(["popular", "subjects"] as const).map((k) => (
              <Section key={k} title={t(`library.report.${k}`)}>
                {r[k].length ? (
                  <ul className="lines">
                    {r[k].map((x) => (
                      <li key={x.name}>
                        <strong>{x.name}</strong> <span>{t("library.report.times", { count: x.count })}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <EmptyState>{t("library.report.none")}</EmptyState>
                )}
              </Section>
            ))}
          </>
        )}
      </Loaded>
    </>
  );
}
