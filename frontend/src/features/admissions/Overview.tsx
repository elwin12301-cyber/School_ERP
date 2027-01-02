import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { type Seats, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { usePermissions } from "../../app/permissions";
import { Button, Form, LinkButton, Loading, Notice, Page, SelectField } from "../../components";
import { Loaded } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, saveFile, useStudentSchools } from "../students/data";
import { useAdmissionData, useRounds } from "./data";

/** Which applications each figure counts, as a filter of the list. Free seats have no list. */
const COUNTED = {
  applications: "",
  offered: "&state=offered&holding=1",
  accepted: "&state=accepted",
  admitted: "&state=admitted",
  waiting: "&state=waiting_list",
} as const;

/** How admissions are going, and the list to take away (Story 9). */
export function Overview() {
  const { t } = useTranslation();
  const found = useStudentSchools("admission.view");
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page
      title={t("admissions.overview.title")}
      actions={<LinkButton to={`/applications?school=${found.school.id}`}>{t("admissions.back")}</LinkButton>}
    >
      <SchoolChoice found={found} />
      <Rounds key={found.school.id} schoolId={found.school.id} />
    </Page>
  );
}

function Rounds({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const rounds = useRounds(schoolId);
  const [chosen, setChosen] = useState("");
  return (
    <Loaded query={rounds}>
      {(all) => {
        const round = all.find((r) => r.id === chosen) ?? all[0];
        if (!round) return <Notice>{t("admissions.overview.noRound")}</Notice>;
        return (
          <>
            <SelectField
              label={t("admissions.list.round")}
              value={round.id}
              onChange={(e) => setChosen(e.target.value)}
              options={all.map((r) => ({ value: r.id, label: r.name }))}
            />
            <Figures key={round.id} schoolId={schoolId} campusId={round.campus_id} roundId={round.id} />
          </>
        );
      }}
    </Loaded>
  );
}

function Figures({ schoolId, campusId, roundId }: { schoolId: string; campusId: string; roundId: string }) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const report = useAdmissionData(["report", roundId], () =>
    send(api.GET("/admission-rounds/{round_id}/report", { params: { path: { round_id: roundId } } })),
  );
  const save = useAction(async () => {
    const data = await send(api.GET("/admission-rounds/{round_id}/export", { params: { path: { round_id: roundId } }, parseAs: "blob" }));
    saveFile(data as unknown as Blob, "applications.xlsx");
  });
  const number = (row: Seats, figure: keyof typeof COUNTED) => (
    <Link to={`/applications?school=${schoolId}&class=${row.round_class_id}${COUNTED[figure]}`}>{row[figure]}</Link>
  );
  const figures = Object.keys(COUNTED) as (keyof typeof COUNTED)[];
  return (
    <Loaded query={report}>
      {(now) => (
        <>
          <div className="wide-table" tabIndex={0} role="region" aria-label={t("admissions.overview.byClass")}>
            <table>
              <caption>{t("admissions.overview.byClass")}</caption>
              <thead>
                <tr>
                  {["class", "seats", ...figures, "free"].map((name) => (
                    <th key={name} scope="col">
                      {t(`admissions.overview.${name}`)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {now.classes.map((row) => (
                  <tr key={row.round_class_id}>
                    <th scope="row">{row.class_name}</th>
                    <td>{row.seats}</td>
                    {figures.map((name) => (
                      <td key={name}>{number(row, name)}</td>
                    ))}
                    <td>{row.free}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="wide-table" tabIndex={0} role="region" aria-label={t("admissions.overview.bySource")}>
            <table>
              <caption>{t("admissions.overview.bySource")}</caption>
              <thead>
                <tr>
                  {["source", "enquiries", "applications", "admitted"].map((name) => (
                    <th key={name} scope="col">
                      {t(`admissions.overview.${name}`)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {now.sources.map((row) => (
                  <tr key={row.source}>
                    <th scope="row">{t(`admissions.enquiries.sources.${row.source}`)}</th>
                    <td>{row.enquiries}</td>
                    <td>{row.applications}</td>
                    <td>{row.admitted}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>{t("admissions.overview.sourceNote")}</p>
          {can("admission.export", schoolId, campusId) && (
            <Form error={save.error} onSubmit={() => void save.run()}>
              <div className="actions">
                <Button type="submit" isPending={save.pending}>
                  {t("admissions.overview.download")}
                </Button>
              </div>
            </Form>
          )}
        </>
      )}
    </Loaded>
  );
}
