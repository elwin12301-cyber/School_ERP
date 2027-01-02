import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, Details, Notice, Section } from "../../components";
import { saveFile } from "../students/data";
import { useHrData } from "./data";

/** Who works where and what runs out soon (Story 6). */
export function StaffReport({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const [shown, setShown] = useState(false);
  return (
    <Section title={t("staffing.report.title")}>
      {shown ? (
        <Report schoolId={schoolId} />
      ) : (
        <div>
          <Button onPress={() => setShown(true)}>{t("staffing.report.show")}</Button>
        </div>
      )}
    </Section>
  );
}

function Report({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const dates = useDates();
  const { canAnywhere } = usePermissions();
  const path = { params: { path: { school_id: schoolId } } };
  const report = useHrData(["report", schoolId], () => send(api.GET("/hr/schools/{school_id}/report", path)));
  const download = useAction(async () => {
    const data = await send(api.GET("/hr/schools/{school_id}/export", { ...path, parseAs: "blob" }));
    saveFile(data as unknown as Blob, "staff.xlsx");
  });
  if (!report.data) return null;
  const { by_type, by_campus, expiring } = report.data;
  return (
    <>
      <h3>{t("staffing.report.byType")}</h3>
      <Details items={by_type.map((c) => [t(`staffing.staff.employment.${c.name}`), String(c.count)])} />
      <h3>{t("staffing.report.byCampus")}</h3>
      <Details items={by_campus.map((c) => [c.name, String(c.count)])} />
      <h3>{t("staffing.report.expiring")}</h3>
      {expiring.length === 0 && <p>{t("staffing.report.nothing")}</p>}
      <ul className="plain">
        {expiring.map((e, i) => (
          <li key={i}>
            <Link to={`/staff-records/${e.staff_id}`}>{e.full_name}</Link>
            <span>
              {t(`staffing.documents.kinds.${e.kind}`)}, {dates.date(e.expires_on)}
            </span>
          </li>
        ))}
      </ul>
      {canAnywhere("hr.export") && (
        <>
          {download.error && <Notice kind="error">{download.error.message}</Notice>}
          <div>
            <Button isPending={download.pending} onPress={() => void download.run()}>
              {t("staffing.report.download")}
            </Button>
          </div>
        </>
      )}
    </>
  );
}
