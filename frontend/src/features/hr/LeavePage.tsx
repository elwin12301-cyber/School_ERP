import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type LeaveType, type StaffLeave, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  CheckField,
  Dialog,
  Form,
  LinkButton,
  Loading,
  Page,
  Section,
  SelectField,
  Table,
  TextField,
  usePages,
} from "../../components";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { HR, useHrData } from "./data";

const SHOWN = ["waiting", "away", "approved", "refused", "cancelled"] as const;

/** Requests to decide, who is away, and the kinds of leave (Story 2). */
export function LeavePage() {
  const { t } = useTranslation();
  const found = useStudentSchools("hr.view");
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page
      title={t("staffing.leave.title")}
      actions={<LinkButton to={`/staff-records?school=${found.school.id}`}>{t("staffing.staff.back")}</LinkButton>}
    >
      <SchoolChoice found={found} />
      <Requests key={`requests-${found.school.id}`} schoolId={found.school.id} />
      <Types key={`types-${found.school.id}`} schoolId={found.school.id} />
    </Page>
  );
}

function Requests({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const dates = useDates();
  const { canAnywhere } = usePermissions();
  const [shown, setShown] = useState<(typeof SHOWN)[number]>("waiting");
  const [on, setOn] = useState(() => new Date().toLocaleDateString("en-CA"));
  const [deciding, setDeciding] = useState<StaffLeave | null>(null);
  const pages = usePages<StaffLeave>([HR, "leaves", schoolId, shown, on], (cursor) => {
    const query = shown === "away" ? { on, cursor } : { status: shown, cursor };
    return send(api.GET("/hr/schools/{school_id}/leaves", { params: { path: { school_id: schoolId }, query } }));
  });
  const decides = canAnywhere("hr.leave");
  return (
    <>
      <SelectField
        label={t("staffing.leave.show")}
        value={shown}
        onChange={(e) => setShown(e.target.value as (typeof SHOWN)[number])}
        options={SHOWN.map((s) => ({ value: s, label: t(`staffing.leave.shown.${s}`) }))}
      />
      {shown === "away" && <TextField type="date" label={t("staffing.leave.on")} value={on} onChange={setOn} isRequired />}
      <Table
        label={t("staffing.leave.title")}
        pages={pages}
        rowKey={(r) => r.id}
        empty={t("staffing.leave.none")}
        columns={[
          { title: t("staffing.staff.name"), cell: (r) => r.full_name },
          { title: t("staffing.leave.days"), cell: (r) => dates.range(r.first_day, r.last_day) },
          { title: t("staffing.leave.type"), cell: (r) => `${r.type_name}, ${r.days / 100}` },
          { title: t("staffing.leave.classes"), cell: (r) => r.classes.join(", ") },
          {
            title: t("staffing.leave.action"),
            cell: (r) =>
              decides && (r.status === "waiting" || r.status === "approved") ? (
                <Button aria-label={t("staffing.leave.decideOf", { name: r.full_name })} onPress={() => setDeciding(r)}>
                  {t("staffing.leave.decide")}
                </Button>
              ) : null,
          },
        ]}
      />
      {deciding && <Decide row={deciding} onClose={() => setDeciding(null)} />}
    </>
  );
}

function Decide({ row, onClose }: { row: StaffLeave; onClose: () => void }) {
  const { t } = useTranslation();
  const dates = useDates();
  const save = useAction(
    (decision: "approve" | "refuse" | "cancel", note: string) =>
      send(
        api.POST("/hr/leaves/{leave_id}", {
          params: { path: { leave_id: row.id } },
          body: { version: row.version, decision, ...(note && { note }) },
        }),
      ),
    { refresh: [HR], success: t("staffing.leave.decided"), onDone: onClose },
  );
  const [note, setNote] = useState("");
  return (
    <Dialog title={row.full_name} onClose={onClose}>
      <p>
        {row.type_name}, {dates.range(row.first_day, row.last_day)}, {t("staffing.leave.dayCount", { days: row.days / 100 })}
      </p>
      {row.reason && <p>{row.reason}</p>}
      {row.unpaid_days > 0 && <p>{t("staffing.leave.unpaid", { days: row.unpaid_days / 100 })}</p>}
      <Form error={save.error} onSubmit={() => void save.run(row.status === "approved" ? "cancel" : "approve", note)}>
        <TextField name="note" label={t("staffing.leave.note")} hint={t("staffing.leave.noteHint")} value={note} onChange={setNote} maxLength={500} />
        <div className="actions">
          {row.status === "approved" ? (
            <Button type="submit" kind="danger" isPending={save.pending}>
              {t("staffing.leave.cancel")}
            </Button>
          ) : (
            <>
              <Button type="submit" kind="primary" isPending={save.pending}>
                {t("staffing.leave.approve")}
              </Button>
              <Button onPress={() => void save.run("refuse", note)}>{t("staffing.leave.refuse")}</Button>
            </>
          )}
          <Button onPress={onClose}>{t("common.close")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function Types({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const [editing, setEditing] = useState<LeaveType | "new" | null>(null);
  const types = useHrData(["types", schoolId], () =>
    send(api.GET("/hr/schools/{school_id}/leave-types", { params: { path: { school_id: schoolId } } })),
  );
  const may = can("hr.setup", schoolId);
  return (
    <Section title={t("staffing.leave.types")}>
      {types.data?.items.length === 0 && <p>{t("staffing.leave.noTypes")}</p>}
      <ul className="plain">
        {types.data?.items.map((k) => (
          <li key={k.id}>
            <span>
              {k.name}
              <span className="hint">
                {" "}
                {t("staffing.leave.perYear", { days: k.days_per_year })}
                {!k.paid && `, ${t("staffing.leave.withoutPay")}`}
                {!k.active && `, ${t("staffing.leave.notUsed")}`}
              </span>
            </span>
            {may && (
              <Button aria-label={t("academics.editNamed", { name: k.name })} onPress={() => setEditing(k)}>
                {t("common.edit")}
              </Button>
            )}
          </li>
        ))}
      </ul>
      {may && (
        <div>
          <Button onPress={() => setEditing("new")}>{t("staffing.leave.addType")}</Button>
        </div>
      )}
      {editing && <TypeForm schoolId={schoolId} type={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}
    </Section>
  );
}

function TypeForm({ schoolId, type, onClose }: { schoolId: string; type: LeaveType | null; onClose: () => void }) {
  const { t } = useTranslation();
  const [half, setHalf] = useState(type?.half_days ?? true);
  const [paid, setPaid] = useState(type?.paid ?? true);
  const [active, setActive] = useState(type?.active ?? true);
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.PUT("/hr/schools/{school_id}/leave-types", {
          params: { path: { school_id: schoolId } },
          body: {
            ...(type && { id: type.id }),
            version: type?.version ?? 0,
            name: v.name ?? "",
            days_per_year: Number(v.days_per_year),
            carry_over: Number(v.carry_over),
            half_days: half,
            paid,
            active,
          },
        }),
      ),
    { refresh: [HR], success: t("staffing.leave.typeSaved"), onDone: onClose },
  );
  return (
    <Dialog title={type ? type.name : t("staffing.leave.addType")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <TextField name="name" label={t("staffing.leave.typeName")} defaultValue={type?.name} isRequired maxLength={100} />
        <TextField name="days_per_year" type="number" label={t("staffing.leave.daysPerYear")} defaultValue={String(type?.days_per_year ?? "")} isRequired />
        <TextField name="carry_over" type="number" label={t("staffing.leave.carryOver")} defaultValue={String(type?.carry_over ?? 0)} isRequired />
        <CheckField label={t("staffing.leave.halfAllowed")} isSelected={half} onChange={setHalf} />
        <CheckField label={t("staffing.leave.paid")} isSelected={paid} onChange={setPaid} />
        <CheckField label={t("staffing.leave.inUse")} isSelected={active} onChange={setActive} />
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
