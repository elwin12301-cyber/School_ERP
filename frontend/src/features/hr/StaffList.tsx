import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";

import { type StaffRecord, type StaffSettings, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  CheckField,
  Dialog,
  FieldGroup,
  Form,
  LinkButton,
  Loading,
  Notice,
  Page,
  Section,
  SelectField,
  Table,
  TextField,
  usePages,
} from "../../components";
import { Loaded } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { HR, WEEK, useHrData } from "./data";
import { StaffForm } from "./StaffForm";
import { StaffReport } from "./StaffReport";

/** The people who work at a school (Story 1). */
export function StaffList() {
  const { t } = useTranslation();
  const found = useStudentSchools("hr.view");
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page title={t("staffing.staff.title")}>
      <SchoolChoice found={found} />
      <School key={found.school.id} schoolId={found.school.id} campuses={found.campuses} />
    </Page>
  );
}

function School({ schoolId, campuses }: { schoolId: string; campuses: { id: string; name: string }[] }) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const [editing, setEditing] = useState(false);
  const settings = useHrData(["settings", schoolId], () =>
    send(api.GET("/hr/schools/{school_id}/settings", { params: { path: { school_id: schoolId } } })),
  );
  return (
    <Loaded query={settings}>
      {(now) => (
        <>
          {!now.enabled && <Notice>{t("staffing.settings.off")}</Notice>}
          {can("hr.setup", schoolId) && (
            <div>
              <Button onPress={() => setEditing(true)}>{t("staffing.settings.title")}</Button>
            </div>
          )}
          {editing && <Settings now={now} onClose={() => setEditing(false)} />}
          {now.enabled && (
            <div className="actions">
              <LinkButton to={`/staff-records/leave?school=${schoolId}`}>{t("staffing.leave.title")}</LinkButton>
              {can("hr.attendance", schoolId) || campuses.some((c) => can("hr.attendance", schoolId, c.id)) ? (
                <LinkButton to={`/staff-records/attendance?school=${schoolId}`}>{t("staffing.attendance.title")}</LinkButton>
              ) : null}
            </div>
          )}
          {now.enabled && <People schoolId={schoolId} campuses={campuses} />}
          {now.enabled && <StaffReport schoolId={schoolId} />}
        </>
      )}
    </Loaded>
  );
}

function People({ schoolId, campuses }: { schoolId: string; campuses: { id: string; name: string }[] }) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [left, setLeft] = useState(false);
  const [adding, setAdding] = useState(false);
  const mayAdd = campuses.filter((c) => can("hr.manage", schoolId, c.id));
  const pages = usePages<StaffRecord>([HR, "list", schoolId, q, left], (cursor) =>
    send(
      api.GET("/hr/schools/{school_id}/staff", {
        params: { path: { school_id: schoolId }, query: { q: q || undefined, left, cursor } },
      }),
    ),
  );
  return (
    <>
      <TextField type="search" label={t("staffing.staff.search")} value={q} onChange={setQ} />
      <CheckField label={t("staffing.staff.showLeft")} isSelected={left} onChange={setLeft} />
      {mayAdd.length > 0 && (
        <div>
          <Button kind="primary" onPress={() => setAdding(true)}>
            {t("staffing.staff.add")}
          </Button>
        </div>
      )}
      <Table
        label={t("staffing.staff.title")}
        pages={pages}
        rowKey={(r) => r.id}
        empty={t("staffing.staff.none")}
        columns={[
          { title: t("staffing.staff.name"), cell: (r) => <Link to={`/staff-records/${r.id}`}>{r.full_name}</Link> },
          { title: t("staffing.staff.number"), cell: (r) => r.employee_number },
          { title: t("staffing.staff.designation"), cell: (r) => r.designation },
          { title: t("staffing.staff.phone"), cell: (r) => <a href={`tel:${r.phone}`}>{r.phone}</a> },
        ]}
      />
      {mayAdd.length > 0 && <Corrections schoolId={schoolId} />}
      {adding && (
        <StaffForm
          schoolId={schoolId}
          campuses={mayAdd}
          onClose={() => setAdding(false)}
          onSaved={(row) => void navigate(`/staff-records/${row.id}`)}
        />
      )}
    </>
  );
}

function Corrections({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const list = useHrData(["corrections", schoolId], () =>
    send(api.GET("/hr/schools/{school_id}/corrections", { params: { path: { school_id: schoolId } } })),
  );
  const answer = useAction(
    (id: string, accept: boolean) =>
      send(api.POST("/hr/corrections/{correction_id}", { params: { path: { correction_id: id } }, body: { accept } })),
    { refresh: [HR], success: t("staffing.corrections.answered") },
  );
  const waiting = (list.data?.items ?? []).filter((c) => c.accepted === null);
  if (!waiting.length) return null;
  return (
    <Section title={t("staffing.corrections.waiting")}>
      {answer.error && <Notice kind="error">{answer.error.message}</Notice>}
      <ul className="plain">
        {waiting.map((c) => (
          <li key={c.id}>
            <p>
              <Link to={`/staff-records/${c.staff_id}`}>{c.full_name}</Link>: {c.text}
            </p>
            <div className="actions">
              <Button aria-label={t("staffing.corrections.acceptOf", { name: c.full_name })} onPress={() => void answer.run(c.id, true)}>
                {t("staffing.corrections.accept")}
              </Button>
              <Button aria-label={t("staffing.corrections.refuseOf", { name: c.full_name })} onPress={() => void answer.run(c.id, false)}>
                {t("staffing.corrections.refuse")}
              </Button>
            </div>
          </li>
        ))}
      </ul>
    </Section>
  );
}

function Settings({ now, onClose }: { now: StaffSettings; onClose: () => void }) {
  const { t, i18n } = useTranslation();
  const [enabled, setEnabled] = useState(now.enabled);
  const [teaching, setTeaching] = useState(now.teaching_offs);
  const [others, setOthers] = useState(now.other_offs);
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.PATCH("/hr/schools/{school_id}/settings", {
          params: { path: { school_id: now.school_id } },
          body: {
            version: now.version,
            enabled,
            teaching_offs: teaching,
            other_offs: others,
            number_prefix: v.number_prefix,
            leave_year_month: Number(v.leave_year_month),
            day_basis: v.day_basis as StaffSettings["day_basis"],
          },
        }),
      ),
    { refresh: [HR], success: t("staffing.settings.saved"), onDone: onClose },
  );
  const month = new Intl.DateTimeFormat(`${i18n.language}-IN`, { month: "long", timeZone: "UTC" });
  const week = (chosen: number[], set: (days: number[]) => void) =>
    WEEK.map((day) => (
      <CheckField
        key={day}
        label={t(`staffing.days.${day}`)}
        isSelected={chosen.includes(day)}
        onChange={(on) => set(on ? [...chosen, day] : chosen.filter((d) => d !== day))}
      />
    ));
  return (
    <Dialog title={t("staffing.settings.title")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <CheckField label={t("staffing.settings.enabled")} isSelected={enabled} onChange={setEnabled} />
        <TextField name="number_prefix" label={t("staffing.settings.number_prefix")} defaultValue={now.number_prefix} isRequired maxLength={10} />
        <SelectField
          name="leave_year_month"
          label={t("staffing.settings.leave_year_month")}
          defaultValue={String(now.leave_year_month)}
          options={Array.from({ length: 12 }, (_, i) => ({ value: String(i + 1), label: month.format(Date.UTC(2027, i, 1)) }))}
        />
        <SelectField
          name="day_basis"
          label={t("staffing.settings.day_basis")}
          hint={t("staffing.settings.day_basisHint")}
          defaultValue={now.day_basis}
          options={["month", "thirty", "twenty_six"].map((b) => ({ value: b, label: t(`staffing.settings.basis.${b}`) }))}
        />
        <FieldGroup legend={t("staffing.settings.teaching_offs")} errorName="teaching_offs">
          {week(teaching, setTeaching)}
        </FieldGroup>
        <FieldGroup legend={t("staffing.settings.other_offs")} errorName="other_offs">
          {week(others, setOthers)}
        </FieldGroup>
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
