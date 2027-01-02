import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type StaffRecord, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, CheckField, Dialog, FieldGroup, Form, SelectField, TextField } from "../../components";
import { EMPLOYMENT, GENDERS, HR, WEEK, filled, useHrData } from "./data";

type Props = {
  schoolId: string;
  campuses: { id: string; name: string }[];
  record?: StaffRecord;
  onClose: () => void;
  onSaved: (record: StaffRecord) => void;
};

const OPTIONAL = ["email", "address", "emergency_name", "emergency_phone", "department", "qualifications", "earlier_work"] as const;

/** Adds a person, or changes a record. */
export function StaffForm({ schoolId, campuses, record, onClose, onSaved }: Props) {
  const { t } = useTranslation();
  const [account, setAccount] = useState("");
  const [teaching, setTeaching] = useState(record?.teaching ?? false);
  const [ownDays, setOwnDays] = useState(record?.weekly_offs != null);
  const [days, setDays] = useState<number[]>(record?.weekly_offs ?? [7]);
  const [anyway, setAnyway] = useState(false);
  const accounts = useHrData(["accounts", schoolId], () =>
    send(api.GET("/hr/schools/{school_id}/accounts", { params: { path: { school_id: schoolId } } })),
  );
  const save = useAction(
    (values: Record<string, string>) => {
      if (record) {
        const emptied = Object.fromEntries(OPTIONAL.map((name) => [name, values[name] || null]));
        const body = {
          ...filled(values),
          ...emptied,
          ...(account && { user_id: account }),
          teaching,
          weekly_offs: ownDays ? days : null,
          version: record.version,
        };
        return send(api.PATCH("/hr/staff/{staff_id}", { params: { path: { staff_id: record.id } }, body }));
      }
      const body = { ...filled(values), ...(account && { user_id: account }), teaching, confirm_duplicate: anyway };
      return send(api.POST("/hr/schools/{school_id}/staff", { params: { path: { school_id: schoolId } }, body: body as never }));
    },
    { refresh: [HR], success: t("staffing.staff.saved"), onDone: onSaved },
  );
  const linked = record?.user_id != null;
  return (
    <Dialog title={record ? t("staffing.staff.change") : t("staffing.staff.add")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        {!linked && (accounts.data?.items.length ?? 0) > 0 && (
          <SelectField
            name=""
            errorName="user_id"
            label={t("staffing.staff.account")}
            hint={t("staffing.staff.accountHint")}
            value={account}
            onChange={(e) => setAccount(e.target.value)}
            options={[
              { value: "", label: t("staffing.staff.noAccount") },
              ...(accounts.data?.items ?? []).map((a) => ({ value: a.user_id, label: `${a.full_name} (${a.username})` })),
            ]}
          />
        )}
        {!account && (
          <TextField name="full_name" label={t("staffing.staff.name")} defaultValue={record?.full_name} isRequired maxLength={100} />
        )}
        <SelectField
          name="campus_id"
          label={t("staffing.staff.campus")}
          defaultValue={record?.campus_id}
          options={campuses.map((c) => ({ value: c.id, label: c.name }))}
        />
        <TextField name="born_on" type="date" label={t("staffing.staff.born_on")} defaultValue={record?.born_on} isRequired />
        <SelectField
          name="gender"
          label={t("staffing.staff.gender")}
          defaultValue={record?.gender}
          options={GENDERS.map((g) => ({ value: g, label: t(`staffing.staff.genders.${g}`) }))}
        />
        <TextField name="phone" type="tel" label={t("staffing.staff.phone")} defaultValue={record?.phone} isRequired />
        <TextField name="email" type="email" label={t("staffing.staff.email")} defaultValue={record?.email ?? ""} />
        <TextField name="address" label={t("staffing.staff.address")} defaultValue={record?.address ?? ""} maxLength={1000} />
        <TextField name="emergency_name" label={t("staffing.staff.emergency_name")} defaultValue={record?.emergency_name ?? ""} maxLength={100} />
        <TextField name="emergency_phone" type="tel" label={t("staffing.staff.emergency_phone")} defaultValue={record?.emergency_phone ?? ""} />
        <TextField name="designation" label={t("staffing.staff.designation")} defaultValue={record?.designation} isRequired maxLength={100} />
        <TextField name="department" label={t("staffing.staff.department")} defaultValue={record?.department ?? ""} maxLength={100} />
        <CheckField label={t("staffing.staff.teaching")} isSelected={teaching} onChange={setTeaching} />
        <SelectField
          name="employment_type"
          label={t("staffing.staff.employment_type")}
          defaultValue={record?.employment_type}
          options={EMPLOYMENT.map((e) => ({ value: e, label: t(`staffing.staff.employment.${e}`) }))}
        />
        <TextField name="joined_on" type="date" label={t("staffing.staff.joined_on")} defaultValue={record?.joined_on} isRequired />
        <TextField name="qualifications" label={t("staffing.staff.qualifications")} defaultValue={record?.qualifications ?? ""} maxLength={1000} />
        <TextField name="earlier_work" label={t("staffing.staff.earlier_work")} defaultValue={record?.earlier_work ?? ""} maxLength={1000} />
        {record && (
          <>
            <CheckField label={t("staffing.staff.ownDays")} isSelected={ownDays} onChange={setOwnDays} />
            {ownDays && (
              <FieldGroup legend={t("staffing.settings.offs")} errorName="weekly_offs">
                {WEEK.map((day) => (
                  <CheckField
                    key={day}
                    label={t(`staffing.days.${day}`)}
                    isSelected={days.includes(day)}
                    onChange={(on) => setDays(on ? [...days, day] : days.filter((d) => d !== day))}
                  />
                ))}
              </FieldGroup>
            )}
          </>
        )}
        {save.error?.code === "possible_duplicate" && (
          <CheckField label={t("staffing.staff.addAnyway")} isSelected={anyway} onChange={setAnyway} />
        )}
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("common.save")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
