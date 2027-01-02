import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type Applicant, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, CheckField, Dialog, Form, Notice, SelectField, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { SectionChoice } from "../students/data";
import { ADMISSIONS, useAdmissionData, useRounds } from "./data";

/** Making the student. The person says who is already known; nothing is typed again. */
export function AdmitDialog({ now, onClose }: { now: Applicant; onClose: () => void }) {
  const { t } = useTranslation();
  const dates = useDates();
  const rounds = useRounds(now.school_id);
  const proposal = useAdmissionData(["proposal", now.id], () =>
    send(api.GET("/admission-applications/{application_id}/admission-proposal", { params: { path: { application_id: now.id } } })),
  );
  const [same, setSame] = useState<Record<number, boolean>>({});
  const [another, setAnother] = useState(false);
  const round = rounds.data?.find((r) => r.classes.some((c) => c.id === now.round_class_id));
  const admit = useAction(
    (v: Record<string, string>) => {
      const matches = (proposal.data?.guardians ?? []).filter((g) => same[g.position]);
      const body = {
        version: now.version,
        joined_on: v.joined_on ?? "",
        admission_number: v.admission_number?.trim() || undefined,
        section_id: v.section_id || undefined,
        student_id: v.student_id || undefined,
        guardian_matches: Object.fromEntries(matches.map((g) => [String(g.position), g.guardian_id])),
        confirm_duplicate: another,
      };
      return send(api.POST("/admission-applications/{application_id}/admit", { params: { path: { application_id: now.id } }, body }));
    },
    { refresh: [ADMISSIONS, "students"], success: t("admissions.admit.done"), onDone: onClose },
  );
  return (
    <Dialog title={t("admissions.admit.title", { name: now.full_name })} onClose={onClose}>
      <Loaded query={proposal}>
        {(known) => (
          <Form error={admit.error} onSubmit={(v) => void admit.run(v)}>
            <TextField name="joined_on" type="date" label={t("admissions.admit.joined")} defaultValue={new Date().toLocaleDateString("sv-SE")} isRequired />
            <TextField name="admission_number" label={t("admissions.admit.number")} hint={t("admissions.admit.numberHint", { number: known.admission_number })} maxLength={30} />
            {round && <SectionChoice schoolId={now.school_id} yearId={round.year_id} campusId={round.campus_id} />}
            {known.students.length > 0 && (
              <>
                <Notice>
                  <p>{t("admissions.admit.sameName")}</p>
                </Notice>
                <SelectField
                  name="student_id"
                  label={t("admissions.admit.sameChild")}
                  options={[
                    { value: "", label: t("admissions.admit.newStudent") },
                    ...known.students.map((s) => ({ value: s.id, label: `${s.full_name}, ${dates.date(s.born_on)}` })),
                  ]}
                />
                <CheckField label={t("admissions.admit.another")} isSelected={another} onChange={setAnother} />
              </>
            )}
            {known.guardians.map((g) => (
              <CheckField
                key={`${g.position}-${g.guardian_id}`}
                label={t("admissions.admit.sameGuardian", { typed: now.guardians[g.position]?.name, known: g.name })}
                isSelected={same[g.position] ?? false}
                onChange={(on) => setSame({ ...same, [g.position]: on })}
              />
            ))}
            <div className="actions">
              <Button type="submit" kind="primary" isPending={admit.pending}>
                {t("admissions.admit.button")}
              </Button>
              <Button onPress={onClose}>{t("common.cancel")}</Button>
            </div>
          </Form>
        )}
      </Loaded>
    </Dialog>
  );
}
