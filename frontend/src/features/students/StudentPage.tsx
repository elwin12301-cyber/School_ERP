import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams } from "react-router";

import { api, type GuardianLink, type GuardianMatch, send, type Student } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  ChangedNotice,
  CheckField,
  ConfirmDialog,
  Details,
  Dialog,
  EmptyState,
  Form,
  LinkButton,
  Notice,
  Page,
  Section,
  SelectField,
  Status,
  TextField,
} from "../../components";
import { Loaded, useSeenVersion } from "../academics/data";
import { StudentAttendance } from "../attendance/StudentAttendance";
import { StudentResults } from "../exams/ReportCardsPage";
import { Admissions } from "./AdmissionForms";
import { Consents } from "./Consents";
import { Documents } from "./Documents";
import { FileField } from "./FileField";
import { GuardianSearch } from "./GuardianSearch";
import { Places } from "./PlaceForms";
import { RestrictedDetails } from "./RestrictedDetails";
import { MoreDetails, optional } from "./StudentForm";
import {
  formOf,
  type Gender,
  GENDERS,
  Photo,
  type Relation,
  RelationField,
  STUDENTS,
  useBirthday,
  usePlaceText,
  useStudent,
} from "./data";

export function StudentPage() {
  const { id = "" } = useParams();
  return <Loaded query={useStudent(id)}>{(student) => <StudentDetails key={student.id} student={student} />}</Loaded>;
}

function StudentDetails({ student }: { student: Student }) {
  const { t } = useTranslation();
  const dates = useDates();
  const birthday = useBirthday();
  const placeText = usePlaceText();
  const { canAnywhere } = usePermissions();
  const [asking, setAsking] = useState<"edit" | "photo" | "delete" | null>(null);
  const may = (what: Student["can"][number]) => student.can.includes(what);
  const changes = may("change") && !student.earlier_only;
  const portal = canAnywhere("portal.view") && !!student.contacts;
  const { personal } = student;
  const close = () => setAsking(null);
  const shown = (value: string | null) => value ?? t("students.notRecorded");
  return (
    <Page title={student.full_name} actions={<LinkButton to="/students">{t("students.back")}</LinkButton>}>
      {student.earlier_only && <Notice>{t("students.earlierOnly")}</Notice>}
      <div className="person wide">
        <Photo student={student} large />
        <Details
          items={[
            [t("users.status"), <Status value={student.status} />],
            [t("students.number"), student.admission_number],
            [t("students.classAndSection"), placeText(student.place)],
            ...(student.place?.roll_number ? [[t("students.roll"), student.place.roll_number] as [string, number]] : []),
            ...(personal
              ? ([
                  [t("students.bornOn"), dates.date(personal.born_on)],
                  [t("students.gender"), t(`students.genders.${personal.gender}`)],
                  [t("students.motherTongue"), shown(personal.mother_tongue)],
                  [t("students.nationality"), shown(personal.nationality)],
                  [t("students.previousSchool"), shown(personal.previous_school)],
                ] as [string, string][])
              : student.birthday
                ? ([[t("students.birthday"), birthday(student.birthday)]] as [string, string][])
                : []),
          ]}
        />
      </div>
      {(changes || canAnywhere("fee.view") || portal || (canAnywhere("audit.view") && may("see_personal"))) && (
        <div className="actions">
          {changes && <Button onPress={() => setAsking("edit")}>{t("students.edit")}</Button>}
          {changes && <Button onPress={() => setAsking("photo")}>{t("students.photo")}</Button>}
          {canAnywhere("audit.view") && may("see_personal") && (
            <LinkButton to={`/activity?about=${student.id}`}>{t("students.history")}</LinkButton>
          )}
          {canAnywhere("fee.view") && <LinkButton to={`/fees/students/${student.id}`}>{t("fees.title")}</LinkButton>}
          {portal && <LinkButton to={`/students/${student.id}/portal`}>{t("portalAccess.title")}</LinkButton>}
          {changes && !student.places.length && (
            <Button kind="quiet" onPress={() => setAsking("delete")}>
              {t("students.delete")}
            </Button>
          )}
        </div>
      )}
      {student.contacts && <Contacts student={student} contacts={student.contacts} changes={changes} />}
      <StudentAttendance student={student} />
      <StudentResults studentId={student.id} />
      {may("see_personal") && <Places student={student} changes={may("enrol") && !student.earlier_only} />}
      {may("see_personal") && <Admissions student={student} />}
      {may("see_restricted") && !student.earlier_only && <RestrictedDetails student={student} changes={changes} />}
      {may("see_restricted") && <Documents student={student} changes={may("change")} />}
      {may("see_personal") && <Consents student={student} changes={changes} />}
      {asking === "edit" && personal && <EditStudent student={student} personal={personal} onClose={close} />}
      {asking === "photo" && <ChangePhoto student={student} onClose={close} />}
      {asking === "delete" && <DeleteStudent student={student} onClose={close} />}
    </Page>
  );
}

type EditProps = { student: Student; personal: NonNullable<Student["personal"]>; onClose: () => void };

function EditStudent({ student, personal, onClose }: EditProps) {
  const { t } = useTranslation();
  const dates = useDates();
  const [identity, setIdentity] = useState(false);
  const save = useAction(
    (v: Record<string, string>, version: number) =>
      send(
        api.PATCH("/students/{student_id}", {
          params: { path: { student_id: student.id } },
          body: {
            version,
            full_name: v.full_name,
            born_on: v.born_on,
            gender: v.gender as Gender,
            ...(student.contacts ? { address: optional(v.address) } : {}),
            mother_tongue: optional(v.mother_tongue),
            nationality: optional(v.nationality),
            previous_school: optional(v.previous_school),
            reason: optional(v.reason),
          } as never,
        }),
      ),
    { refresh: [STUDENTS], success: t("students.saved"), onDone: onClose },
  );
  const version = useSeenVersion(student.version, save.error);
  return (
    <Dialog title={t("students.edit")} onClose={onClose}>
      <ChangedNotice
        error={save.error}
        refresh={STUDENTS}
        items={[
          [t("students.fullName"), student.full_name],
          [t("students.bornOn"), dates.date(personal.born_on)],
          [t("students.gender"), t(`students.genders.${personal.gender}`)],
        ]}
      />
      <Form
        error={save.error}
        onSubmit={(v) => {
          const changed =
            v.full_name !== student.full_name || v.born_on !== personal.born_on || v.gender !== personal.gender;
          if (changed && !v.reason) return setIdentity(true);
          void save.run(v, version);
        }}
      >
        <TextField name="full_name" label={t("students.fullName")} defaultValue={student.full_name} isRequired maxLength={200} autoFocus />
        <TextField name="born_on" type="date" label={t("students.bornOn")} defaultValue={personal.born_on} isRequired />
        <SelectField
          name="gender"
          label={t("students.gender")}
          defaultValue={personal.gender}
          options={GENDERS.map((g) => ({ value: g, label: t(`students.genders.${g}`) }))}
        />
        <MoreDetails now={{ ...personal, address: student.contacts?.address }} address={!!student.contacts} />
        {identity && <Notice>{t("students.reasonNeeded")}</Notice>}
        <TextField name="reason" label={t("common.reason")} hint={t("students.reasonHint")} isRequired={identity} minLength={3} maxLength={500} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("students.save")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function ChangePhoto({ student, onClose }: { student: Student; onClose: () => void }) {
  const { t } = useTranslation();
  const params = { path: { student_id: student.id } };
  const done = { refresh: [STUDENTS], success: t("students.saved"), onDone: onClose };
  const upload = useAction(
    (file: File) => send(api.PUT("/students/{student_id}/photo", { params, ...formOf(file) })),
    done,
  );
  const remove = useAction(() => send(api.DELETE("/students/{student_id}/photo", { params })), done);
  return (
    <Dialog title={t("students.photo")} onClose={onClose}>
      <FileField
        label={t("students.photoFile")}
        hint={t("students.photoHint")}
        accept="image/png,image/jpeg,image/webp"
        action={t("students.photoSave")}
        pending={upload.pending}
        error={upload.error}
        onUpload={(file) => void upload.run(file)}
      />
      <div className="actions">
        {student.photo && (
          <Button kind="quiet" isPending={remove.pending} onPress={() => void remove.run()}>
            {t("students.photoRemove")}
          </Button>
        )}
        <Button onPress={onClose}>{t("common.cancel")}</Button>
      </div>
    </Dialog>
  );
}

function DeleteStudent({ student, onClose }: { student: Student; onClose: () => void }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const remove = useAction(
    async () => {
      await send(api.DELETE("/students/{student_id}", { params: { path: { student_id: student.id } } }));
      void navigate("/students");
    },
    { refresh: [STUDENTS], success: t("students.deleted"), onDone: onClose },
  );
  return (
    <ConfirmDialog
      title={t("students.delete")}
      action={t("students.delete")}
      danger
      pending={remove.pending}
      error={remove.error}
      onConfirm={() => void remove.run()}
      onClose={onClose}
    >
      {t("students.deleteText", { name: student.full_name })}
    </ConfirmDialog>
  );
}

// Guardians

type ContactsProps = { student: Student; contacts: NonNullable<Student["contacts"]>; changes: boolean };

function Contacts({ student, contacts, changes }: ContactsProps) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState<string | null>(null);
  const chosen = contacts.guardians.find((g) => g.id === editing);
  return (
    <Section title={t("students.guardians")}>
      {contacts.address && <Details items={[[t("students.address"), contacts.address]]} />}
      {!contacts.guardians.length && <EmptyState>{t("students.noGuardians")}</EmptyState>}
      <ul className="plain">
        {contacts.guardians.map((link) => (
          <li key={link.id}>
            <span>
              {link.guardian.full_name}{" "}
              {link.is_main && <Status value="mainContact" />} {link.is_emergency && <Status value="emergency" />}
              <span className="hint">
                {t(`students.relations.${link.relationship}`)}
                {link.shared_with > 0 && `, ${t("students.sharedWith", { count: link.shared_with })}`}
              </span>
            </span>
            <span>
              {link.guardian.phone ? (
                <a href={`tel:${link.guardian.phone}`} dir="ltr">
                  {link.guardian.phone}
                </a>
              ) : (
                t("students.noPhone")
              )}
              {[link.guardian.other_phone, link.guardian.email, link.guardian.address].filter(Boolean).map((text) => (
                <span className="hint" key={text}>
                  {text}
                </span>
              ))}
            </span>
            {changes && (
              <Button aria-label={t("academics.editNamed", { name: link.guardian.full_name })} onPress={() => setEditing(link.id)}>
                {t("common.edit")}
              </Button>
            )}
          </li>
        ))}
      </ul>
      {changes && (
        <div>
          <Button onPress={() => setEditing("new")}>{t("students.addGuardian")}</Button>
        </div>
      )}
      {editing === "new" && <AddGuardian student={student} onClose={() => setEditing(null)} />}
      {chosen && <EditGuardian key={chosen.id} link={chosen} onClose={() => setEditing(null)} />}
    </Section>
  );
}

function GuardianFields({ now, prefix = "" }: { now?: GuardianLink["guardian"]; prefix?: string }) {
  const { t } = useTranslation();
  return (
    <>
      <TextField name={`${prefix}full_name`} label={t("students.guardianName")} defaultValue={now?.full_name} isRequired maxLength={200} />
      <TextField name={`${prefix}phone`} type="tel" label={t("students.phone")} hint={t("students.phoneHint")} defaultValue={now?.phone ?? ""} isRequired maxLength={20} />
      <TextField name={`${prefix}other_phone`} type="tel" label={t("students.otherPhone")} defaultValue={now?.other_phone ?? ""} maxLength={20} />
      <TextField name={`${prefix}email`} type="email" label={t("students.email")} defaultValue={now?.email ?? ""} maxLength={254} />
      <TextField name={`${prefix}address`} label={t("students.guardianAddress")} defaultValue={now?.address ?? ""} maxLength={500} />
      <TextField name={`${prefix}occupation`} label={t("students.occupation")} defaultValue={now?.occupation ?? ""} maxLength={100} />
    </>
  );
}

const read = (v: Record<string, string>, prefix = "") => ({
  full_name: v[`${prefix}full_name`] ?? "",
  phone: v[`${prefix}phone`] ?? "",
  other_phone: optional(v[`${prefix}other_phone`]),
  email: optional(v[`${prefix}email`]),
  address: optional(v[`${prefix}address`]),
  occupation: optional(v[`${prefix}occupation`]),
});

function AddGuardian({ student, onClose }: { student: Student; onClose: () => void }) {
  const { t } = useTranslation();
  const [known, setKnown] = useState<GuardianMatch | null>(null);
  const add = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/students/{student_id}/guardians", {
          params: { path: { student_id: student.id } },
          body: {
            relationship: v.relationship as Relation,
            is_main: v.is_main === "on",
            is_emergency: v.is_emergency === "on",
            ...(known ? { guardian_id: known.guardian.id } : { guardian: read(v, "guardian.") }),
          },
        }),
      ),
    { refresh: [STUDENTS], success: t("students.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t("students.addGuardian")} onClose={onClose}>
      <Form error={add.error} onSubmit={(v) => void add.run(v)}>
        {known ? <p>{known.guardian.full_name}</p> : <GuardianFields prefix="guardian." />}
        <div>
          <GuardianSearch known={known} onChoose={setKnown} />
        </div>
        <RelationField name="relationship" />
        <CheckField name="is_main" label={t("students.makeMain")} />
        <CheckField name="is_emergency" label={t("students.emergency")} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={add.pending}>
            {t("students.addGuardian")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function EditGuardian({ link, onClose }: { link: GuardianLink; onClose: () => void }) {
  const { t } = useTranslation();
  const { guardian } = link;
  const params = { path: { link_id: link.id } };
  const options = { refresh: [STUDENTS], success: t("students.saved"), onDone: onClose };
  const save = useAction(async (v: Record<string, string>, version: number, linkVersion: number) => {
    await send(
      api.PATCH("/guardians/{guardian_id}", {
        params: { path: { guardian_id: guardian.id } },
        body: { version, ...read(v) } as never,
      }),
    );
    await send(
      api.PATCH("/guardian-links/{link_id}", {
        params,
        body: {
          version: linkVersion,
          relationship: v.relationship as Relation,
          is_emergency: v.is_emergency === "on",
          ...(v.is_main === "on" ? { is_main: true } : {}),
        } as never,
      }),
    );
  }, options);
  const remove = useAction(() => send(api.DELETE("/guardian-links/{link_id}", { params })), options);
  const version = useSeenVersion(guardian.version, save.error);
  const linkVersion = useSeenVersion(link.version, save.error);
  return (
    <Dialog title={t("students.editGuardian")} onClose={onClose}>
      {link.shared_with > 0 && <Notice>{t("students.sharedNotice", { count: link.shared_with })}</Notice>}
      <ChangedNotice
        error={save.error}
        refresh={STUDENTS}
        items={[
          [t("students.guardianName"), guardian.full_name],
          [t("students.phone"), guardian.phone ?? t("students.noPhone")],
        ]}
      />
      <Form error={save.error ?? remove.error} onSubmit={(v) => void save.run(v, version, linkVersion)}>
        <GuardianFields now={guardian} />
        <RelationField name="relationship" defaultValue={link.relationship} />
        {!link.is_main && <CheckField name="is_main" label={t("students.makeMain")} />}
        <CheckField name="is_emergency" label={t("students.emergency")} defaultSelected={link.is_emergency} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("students.saveGuardian")}
          </Button>
          {!link.is_main && (
            <Button kind="quiet" isPending={remove.pending} onPress={() => void remove.run()}>
              {t("students.removeGuardian")}
            </Button>
          )}
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
