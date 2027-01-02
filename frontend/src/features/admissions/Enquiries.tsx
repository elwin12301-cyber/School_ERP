import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { type Enquiry, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { useMe } from "../../app/session";
import { Button, CheckField, Dialog, Form, LinkButton, Loading, Page, SelectField, Table, TextField, usePages } from "../../components";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { ADMISSIONS } from "./data";

const SHOWN = ["open", "due", "applied", "closed"] as const;
const SOURCES = ["phone", "visit", "referral", "advertisement", "website", "other"] as const;

/** Who asked about admission, and whom to call today (Story 8). */
export function Enquiries() {
  const { t } = useTranslation();
  const found = useStudentSchools("admission.view");
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page title={t("admissions.enquiries.title")} actions={<LinkButton to={`/applications?school=${found.school.id}`}>{t("admissions.back")}</LinkButton>}>
      <SchoolChoice found={found} />
      <List key={found.school.id} schoolId={found.school.id} />
    </Page>
  );
}

function List({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const dates = useDates();
  const { can } = usePermissions();
  const [shown, setShown] = useState<(typeof SHOWN)[number]>("open");
  const [editing, setEditing] = useState<Enquiry | "new" | null>(null);
  const handles = can("admission.handle", schoolId);
  const pages = usePages<Enquiry>([ADMISSIONS, "enquiries", schoolId, shown], (cursor) => {
    const query = shown === "due" ? { due: true, cursor } : { status: shown, cursor };
    return send(api.GET("/admissions/schools/{school_id}/enquiries", { params: { path: { school_id: schoolId }, query } }));
  });
  return (
    <>
      <SelectField
        label={t("admissions.enquiries.show")}
        value={shown}
        onChange={(e) => setShown(e.target.value as (typeof SHOWN)[number])}
        options={SHOWN.map((s) => ({ value: s, label: t(`admissions.enquiries.shown.${s}`) }))}
      />
      {handles && (
        <div>
          <Button kind="primary" onPress={() => setEditing("new")}>
            {t("admissions.enquiries.add")}
          </Button>
        </div>
      )}
      <Table
        label={t("admissions.enquiries.title")}
        pages={pages}
        rowKey={(r) => r.id}
        empty={t("admissions.enquiries.none")}
        columns={[
          { title: t("admissions.enquiries.contact"), cell: (r) => r.contact_name },
          { title: t("apply.guardian.phone"), cell: (r) => <a href={`tel:${r.phone}`}>{r.phone}</a> },
          { title: t("apply.child.full_name"), cell: (r) => r.child_name },
          { title: t("admissions.enquiries.next"), cell: (r) => (r.next_on ? dates.date(r.next_on) : null) },
          { title: t("admissions.enquiries.responsible"), cell: (r) => r.responsible_name },
          {
            title: t("admissions.fees.action"),
            cell: (r) =>
              r.application_id ? (
                <Link to={`/applications/${r.application_id}`}>{t("admissions.enquiries.application")}</Link>
              ) : handles ? (
                <span className="actions">
                  <Button aria-label={t("academics.editNamed", { name: r.contact_name })} onPress={() => setEditing(r)}>
                    {t("admissions.enquiries.open")}
                  </Button>
                  {r.status === "open" && (
                    <LinkButton to={`/applications/new?school=${schoolId}`} state={{ enquiry: r }}>
                      {t("admissions.enquiries.apply")}
                    </LinkButton>
                  )}
                </span>
              ) : null,
          },
        ]}
      />
      {editing === "new" && <Add schoolId={schoolId} onClose={() => setEditing(null)} />}
      {editing && editing !== "new" && <Change now={editing} onClose={() => setEditing(null)} />}
    </>
  );
}

function Add({ schoolId, onClose }: { schoolId: string; onClose: () => void }) {
  const { t } = useTranslation();
  const me = useMe();
  const [mine, setMine] = useState(true);
  const save = useAction(
    (v: Record<string, string>) => {
      const body = {
        contact_name: v.contact_name ?? "",
        phone: v.phone ?? "",
        child_name: v.child_name?.trim() || null,
        source: (v.source ?? "phone") as (typeof SOURCES)[number],
        notes: v.notes?.trim() || null,
        next_on: v.next_on || null,
        responsible_id: mine ? me.id : null,
      };
      return send(api.POST("/admissions/schools/{school_id}/enquiries", { params: { path: { school_id: schoolId } }, body }));
    },
    { refresh: [ADMISSIONS], success: t("admissions.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t("admissions.enquiries.add")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <TextField name="contact_name" label={t("admissions.enquiries.contact")} isRequired maxLength={200} autoFocus />
        <TextField name="phone" type="tel" label={t("apply.guardian.phone")} isRequired maxLength={20} />
        <TextField name="child_name" label={t("apply.child.full_name")} maxLength={200} />
        <SelectField
          name="source"
          label={t("admissions.enquiries.source")}
          options={SOURCES.map((s) => ({ value: s, label: t(`admissions.enquiries.sources.${s}`) }))}
        />
        <TextField name="notes" label={t("admissions.enquiries.notes")} maxLength={500} />
        <TextField name="next_on" type="date" label={t("admissions.enquiries.next")} />
        <CheckField label={t("admissions.enquiries.mine")} isSelected={mine} onChange={setMine} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("admissions.save")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function Change({ now, onClose }: { now: Enquiry; onClose: () => void }) {
  const { t } = useTranslation();
  const me = useMe();
  const [mine, setMine] = useState(now.responsible_id === me.id);
  const [closing, setClosing] = useState(false);
  const save = useAction(
    (v: Record<string, string>) => {
      const body = {
        version: now.version,
        notes: v.notes?.trim() || null,
        next_on: v.next_on || null,
        // Someone else's call stays theirs unless it is taken over here.
        responsible_id: mine ? me.id : now.responsible_id === me.id ? null : now.responsible_id,
        ...(closing ? { status: "closed" as const, reason: v.reason ?? "" } : now.status === "closed" ? { status: "open" as const } : {}),
      };
      return send(api.PATCH("/enquiries/{enquiry_id}", { params: { path: { enquiry_id: now.id } }, body }));
    },
    { refresh: [ADMISSIONS], success: t("admissions.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t("academics.editNamed", { name: now.contact_name })} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <TextField name="notes" label={t("admissions.enquiries.notes")} defaultValue={now.notes ?? ""} maxLength={500} />
        <TextField name="next_on" type="date" label={t("admissions.enquiries.next")} defaultValue={now.next_on ?? ""} />
        <CheckField label={t("admissions.enquiries.mine")} isSelected={mine} onChange={setMine} />
        {now.status === "open" && <CheckField label={t("admissions.enquiries.close")} isSelected={closing} onChange={setClosing} />}
        {closing && <TextField name="reason" label={t("common.reason")} isRequired minLength={3} maxLength={500} />}
        {now.status === "closed" && <p className="hint">{t("admissions.enquiries.reopens")}</p>}
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("admissions.save")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
