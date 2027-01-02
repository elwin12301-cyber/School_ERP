import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, Dialog, Form, Loading, SelectField, TextField } from "../../components";
import { ADMISSIONS, useSettings } from "./data";

const KINDS = ["offer", "waiting", "not_selected"] as const;
type Kind = (typeof KINDS)[number];

/** A person's decision for one or several applications of a school. */
export function DecideDialog({ schoolId, ids, onClose }: { schoolId: string; ids: string[]; onClose: () => void }) {
  const { t } = useTranslation();
  const settings = useSettings(schoolId);
  const [kind, setKind] = useState<Kind>("offer");
  const [full, setFull] = useState(false);
  const save = useAction(
    async (v: Record<string, string>) => {
      const body = {
        application_ids: ids,
        kind,
        reason: v.reason ?? "",
        last_day: kind === "offer" ? v.last_day : undefined,
        over_seats_reason: v.over_seats_reason || undefined,
      };
      try {
        return await send(api.POST("/admissions/schools/{school_id}/decisions", { params: { path: { school_id: schoolId } }, body }));
      } catch (error) {
        if ((error as { code?: string }).code === "seats_full") setFull(true);
        throw error;
      }
    },
    { refresh: [ADMISSIONS], success: t("admissions.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t("admissions.decide.title", { count: ids.length })} onClose={onClose}>
      {settings.data ? (
        <Form error={save.error} onSubmit={(v) => void save.run(v)}>
          <SelectField
            label={t("admissions.decide.what")}
            value={kind}
            onChange={(e) => setKind(e.target.value as Kind)}
            options={KINDS.map((k) => ({ value: k, label: t(`admissions.decide.kinds.${k}`) }))}
          />
          {kind === "offer" && (
            <TextField name="last_day" type="date" label={t("admissions.decide.lastDay")} defaultValue={inDays(settings.data.offer_days)} isRequired />
          )}
          <TextField name="reason" label={t("common.reason")} hint={t("admissions.decide.reasonHint")} isRequired minLength={3} maxLength={500} />
          {full && kind === "offer" && (
            <TextField name="over_seats_reason" label={t("admissions.decide.overSeats")} isRequired minLength={3} maxLength={500} />
          )}
          <div className="actions">
            <Button type="submit" kind="primary" isPending={save.pending}>
              {t("admissions.save")}
            </Button>
            <Button onPress={onClose}>{t("common.cancel")}</Button>
          </div>
        </Form>
      ) : (
        <Loading />
      )}
    </Dialog>
  );
}

/** A date this many days from today, as a date field writes it. */
function inDays(days: number) {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return date.toLocaleDateString("sv-SE");
}
