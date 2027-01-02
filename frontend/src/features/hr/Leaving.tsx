import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type StaffRecord, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, Details, Form, Notice, Section, SelectField, TextField } from "../../components";
import { useMoney } from "../fees/data";
import { saveFile } from "../students/data";
import { HR, useHrData } from "./data";

/** The last working day, what is still open, and letters (Story 5). */
export function Leaving({ record }: { record: StaffRecord }) {
  const { t } = useTranslation();
  const money = useMoney();
  const path = { params: { path: { staff_id: record.id } } };
  const open = useHrData(["leaving", record.id], () => send(api.GET("/hr/staff/{staff_id}/leaving", path)));
  const save = useAction(
    (body: { left_on: string | null; reason?: string; hand_back?: string }) =>
      send(api.PUT("/hr/staff/{staff_id}/leaving", { ...path, body: { version: record.version, ...body } })),
    { refresh: [HR], success: t("staffing.leaving.saved") },
  );
  const gone = !!record.left_on && record.left_on < new Date().toLocaleDateString("en-CA");
  return (
    <Section title={t("staffing.leaving.title")}>
      {open.data && (
        <Details
          items={[
            [t("staffing.leaving.classes"), open.data.classes.join(", ") || t("staffing.leaving.none")],
            [t("staffing.leaving.leaveLeft"), String(open.data.leave_remaining / 100)],
            ...(open.data.advance_owed == null
              ? []
              : ([[t("staffing.leaving.owed"), money(open.data.advance_owed)]] as [string, string][])),
          ]}
        />
      )}
      {record.left_on && <Notice>{t("staffing.leaving.access")}</Notice>}
      {open.data && (
        <Form
          key={record.version}
          error={save.error}
          onSubmit={(v) =>
            void save.run({
              left_on: v.left_on || null,
              ...(v.reason && { reason: v.reason }),
              ...(v.hand_back && { hand_back: v.hand_back }),
            })
          }
        >
          <TextField name="left_on" type="date" label={t("staffing.leaving.lastDay")} defaultValue={record.left_on ?? ""} />
          <TextField name="reason" label={t("common.reason")} defaultValue={record.leaving_reason ?? ""} maxLength={500} />
          <TextField name="hand_back" label={t("staffing.leaving.handBack")} defaultValue={open.data.hand_back ?? ""} maxLength={500} />
          <div className="actions">
            <Button type="submit" isPending={save.pending}>
              {t("common.save")}
            </Button>
          </div>
        </Form>
      )}
      {gone && <Letters staffId={record.id} />}
    </Section>
  );
}

function Letters({ staffId }: { staffId: string }) {
  const { t } = useTranslation();
  const dates = useDates();
  const [kind, setKind] = useState<"experience" | "relieving">("experience");
  const path = { params: { path: { staff_id: staffId } } };
  const list = useHrData(["letters", staffId], () => send(api.GET("/hr/staff/{staff_id}/letters", path)));
  const make = useAction(() => send(api.POST("/hr/staff/{staff_id}/letters", { ...path, body: { kind } })), {
    refresh: [HR],
    success: t("staffing.leaving.made"),
  });
  const download = useAction(async (id: string, number: string) => {
    const data = await send(
      api.GET("/hr/letters/{letter_id}/file", { params: { path: { letter_id: id } }, parseAs: "blob" }),
    );
    saveFile(data as unknown as Blob, `letter-${number}.pdf`);
  });
  return (
    <>
      <h3>{t("staffing.leaving.letters")}</h3>
      {download.error && <Notice kind="error">{download.error.message}</Notice>}
      <ul className="plain">
        {list.data?.items.map((l) => (
          <li key={l.id}>
            <span>
              {t(`staffing.leaving.kinds.${l.kind}`)}
              <span className="hint">
                {" "}
                {l.number}, {dates.date(l.at.slice(0, 10))}
              </span>
            </span>
            <Button
              aria-label={t("staffing.leaving.downloadOf", { number: l.number })}
              onPress={() => void download.run(l.id, l.number)}
            >
              {t("staffing.leaving.download")}
            </Button>
          </li>
        ))}
      </ul>
      <Form error={make.error} onSubmit={() => void make.run()}>
        <SelectField
          label={t("staffing.leaving.letter")}
          value={kind}
          onChange={(e) => setKind(e.target.value as "relieving")}
          options={["experience", "relieving"].map((k) => ({ value: k, label: t(`staffing.leaving.kinds.${k}`) }))}
        />
        <div className="actions">
          <Button type="submit" isPending={make.pending}>
            {t("staffing.leaving.make")}
          </Button>
        </div>
      </Form>
    </>
  );
}
