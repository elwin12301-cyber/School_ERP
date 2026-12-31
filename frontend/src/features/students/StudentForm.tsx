import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";

import { api, type GuardianMatch, send } from "../../api/client";
import { useAction, useAnnounce } from "../../app/actions";
import { today } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, CheckField, Form, LinkButton, Loading, Notice, Page, SelectField, TextField } from "../../components";
import { NotFound } from "../errors/NotFound";
import { GuardianSearch } from "./GuardianSearch";
import {
  type Gender,
  GENDERS,
  type Relation,
  RelationField,
  SchoolChoice,
  SectionChoice,
  STUDENTS,
  useRecords,
  useStudentSchools,
} from "./data";

type Values = Record<string, string>;
type Row = { key: number; known: GuardianMatch | null };

export const optional = (value: string | undefined) => value?.trim() || null;

export function StudentForm() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const announce = useAnnounce();
  const { can } = usePermissions();
  const found = useStudentSchools("student.manage");
  const { school, campuses } = found;
  const [campus, setCampus] = useState("");
  const [rows, setRows] = useState<Row[]>([{ key: 0, known: null }]);
  const [warned, setWarned] = useState("");
  const chosen = campuses.find((c) => c.id === campus) ?? campuses[0];
  const number = useRecords(
    ["next-number", school?.id],
    () =>
      send(
        api.GET("/schools/{school_id}/next-admission-number", { params: { path: { school_id: school?.id ?? "" } } }),
      ),
    !!school,
  );

  const add = useAction(
    (v: Values, sure: boolean) =>
      send(
        api.POST("/schools/{school_id}/students", {
          params: { path: { school_id: school?.id ?? "" } },
          body: {
            full_name: v.full_name ?? "",
            born_on: v.born_on ?? "",
            gender: v.gender as Gender,
            joined_on: v.joined_on ?? "",
            campus_id: chosen?.id ?? "",
            admission_number: v.admission_number === number.data?.number ? null : optional(v.admission_number),
            address: optional(v.address),
            mother_tongue: optional(v.mother_tongue),
            nationality: optional(v.nationality),
            previous_school: optional(v.previous_school),
            section_id: v.section_id || null,
            guardians: rows.map((row, i) => ({
              relationship: v[`guardians.${i}.relationship`] as Relation,
              is_main: i === 0,
              is_emergency: v[`guardians.${i}.emergency`] === "on",
              ...(row.known
                ? { guardian_id: row.known.guardian.id }
                : {
                    guardian: {
                      full_name: v[`guardians.${i}.guardian.full_name`] ?? "",
                      phone: v[`guardians.${i}.guardian.phone`] ?? "",
                      email: optional(v[`guardians.${i}.guardian.email`]),
                    },
                  }),
            })),
            confirm_duplicate: sure,
          },
        }),
      ),
    {
      refresh: [STUDENTS],
      onDone: (student) => {
        announce(t("students.added", { name: student.full_name }));
        void navigate(`/students/${student.id}`);
      },
    },
  );

  if (found.query.isPending) return <Loading />;
  if (!school || !chosen) return <NotFound />;
  return (
    <Page title={t("students.add")} actions={<LinkButton to="/students">{t("students.back")}</LinkButton>}>
      <SchoolChoice found={found} />
      <Form
        key={school.id}
        error={add.error}
        onSubmit={(v) => {
          // The warning counts only for the name and date it was shown for.
          const person = `${v.full_name} ${v.born_on}`;
          const sure = add.error?.code === "possible_duplicate" && warned === person;
          setWarned(person);
          void add.run(v, sure);
        }}
      >
        <h2>{t("students.details")}</h2>
        <TextField name="full_name" label={t("students.fullName")} hint={t("students.fullNameHint")} isRequired maxLength={200} />
        <TextField name="born_on" type="date" label={t("students.bornOn")} isRequired />
        <SelectField
          name="gender"
          label={t("students.gender")}
          required
          defaultValue=""
          options={[
            { value: "", label: t("students.choose") },
            ...GENDERS.map((g) => ({ value: g, label: t(`students.genders.${g}`) })),
          ]}
        />
        {add.error?.code === "possible_duplicate" && (
          <Notice>
            <p>{t("students.duplicate")}</p>
          </Notice>
        )}
        <h2>{t("students.admission")}</h2>
        <TextField
          key={number.data?.number}
          name="admission_number"
          label={t("students.number")}
          hint={t("students.numberHint")}
          defaultValue={number.data?.number ?? ""}
          maxLength={30}
        />
        <TextField name="joined_on" type="date" label={t("students.joinedOn")} defaultValue={today()} isRequired />
        {campuses.length > 1 && (
          <SelectField
            label={t("academics.campus")}
            value={chosen.id}
            errorName="campus_id"
            onChange={(e) => setCampus(e.target.value)}
            options={campuses.map((c) => ({ value: c.id, label: c.name }))}
          />
        )}
        {can("student.enrol", school.id, chosen.id) && (
          <SectionChoice key={chosen.id} schoolId={school.id} campusId={chosen.id} />
        )}
        <h2>{t("students.guardians")}</h2>
        {rows.map((row, i) => (
          <fieldset key={row.key} aria-label={t("students.guardianNumber", { number: i + 1 })}>
            <legend>{i === 0 ? t("students.mainContact") : t("students.guardianNumber", { number: i + 1 })}</legend>
            <div className="rows">
              {row.known ? (
                <Notice>
                  <p>
                    {t("students.sameGuardian", {
                      name: row.known.guardian.full_name,
                      children: row.known.students.map((s) => s.full_name).join(", "),
                    })}
                  </p>
                </Notice>
              ) : (
                <>
                  <TextField name={`guardians.${i}.guardian.full_name`} label={t("students.guardianName")} isRequired maxLength={200} />
                  <TextField
                    name={`guardians.${i}.guardian.phone`}
                    type="tel"
                    label={t("students.phone")}
                    hint={t("students.phoneHint")}
                    isRequired
                    maxLength={20}
                  />
                  <TextField name={`guardians.${i}.guardian.email`} type="email" label={t("students.email")} maxLength={254} />
                </>
              )}
              <RelationField name={`guardians.${i}.relationship`} defaultValue={i === 1 ? "father" : "mother"} />
              {i > 0 && <CheckField name={`guardians.${i}.emergency`} label={t("students.emergency")} />}
              <div className="actions">
                <GuardianSearch
                  schoolId={school.id}
                  known={row.known}
                  onChoose={(known) => setRows(rows.map((r) => (r.key === row.key ? { ...r, known } : r)))}
                />
                {i > 0 && (
                  <Button kind="quiet" onPress={() => setRows(rows.filter((r) => r.key !== row.key))}>
                    {t("students.removeGuardian")}
                  </Button>
                )}
              </div>
            </div>
          </fieldset>
        ))}
        {rows.length < 6 && (
          <div>
            <Button onPress={() => setRows([...rows, { key: Date.now(), known: null }])}>{t("students.addGuardian")}</Button>
          </div>
        )}
        <h2>{t("students.more")}</h2>
        <MoreDetails />
        <p className="hint">{t("students.notCollected")}</p>
        <div className="actions">
          <Button type="submit" kind="primary" isPending={add.pending}>
            {t("students.save")}
          </Button>
        </div>
      </Form>
    </Page>
  );
}

type More = Partial<Record<"address" | "mother_tongue" | "nationality" | "previous_school", string | null>>;

export function MoreDetails({ now = {}, address = true }: { now?: More; address?: boolean }) {
  const { t } = useTranslation();
  return (
    <>
      {address && (
        <TextField name="address" label={t("students.address")} defaultValue={now.address ?? ""} maxLength={500} />
      )}
      <TextField name="mother_tongue" label={t("students.motherTongue")} defaultValue={now.mother_tongue ?? ""} maxLength={50} />
      <TextField name="nationality" label={t("students.nationality")} defaultValue={now.nationality ?? ""} maxLength={50} />
      <TextField name="previous_school" label={t("students.previousSchool")} defaultValue={now.previous_school ?? ""} maxLength={200} />
    </>
  );
}
