import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type Admission, api, send, type Student } from "../../api/client";
import { useAction } from "../../app/actions";
import { today, useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  ConfirmDialog,
  Details,
  Dialog,
  Form,
  Notice,
  Section,
  SelectField,
  Status,
  TextField,
} from "../../components";
import { useSeenVersion } from "../academics/data";
import { useSchools } from "../schools/useSchools";
import { useDocuments } from "./Documents";
import { optional } from "./StudentForm";
import { STUDENTS, useHouses } from "./data";

export const REASONS = ["completed", "other_school", "moved_away", "other"] as const;
type Kind = "edit" | "leave" | "cancel" | "readmit" | "transfer" | "certificate";
type Props = { student: Student; admission: Admission; onClose: () => void };

export function Admissions({ student }: { student: Student }) {
  const { t } = useTranslation();
  const dates = useDates();
  const { can } = usePermissions();
  const [asking, setAsking] = useState<{ kind: Kind; admission: Admission } | null>(null);
  const campuses = (useSchools().data ?? []).flatMap((s) => s.campuses);
  const latest = student.admissions[0];
  const houses = useHouses(latest?.school_id).data ?? [];
  const elsewhere = useCampuses(latest?.school_id, false);
  const close = () => setAsking(null);
  return (
    <Section title={t("students.admissions")}>
      <ul className="plain">
        {student.admissions.map((a) => {
          const enrols = !a.other_school && can("student.enrol", a.school_id, a.campus_id ?? undefined);
          const manages = !a.other_school && can("student.manage", a.school_id, a.campus_id ?? undefined);
          const present = a === latest && !student.earlier_only;
          const buttons: Kind[] = [
            ...(manages && present ? (["edit"] as const) : []),
            ...(enrols && present && !a.last_day ? (["leave"] as const) : []),
            ...(enrols && present && !a.last_day && elsewhere.length ? (["transfer"] as const) : []),
            ...(enrols && a.last_day ? (["certificate"] as const) : []),
            ...(enrols && present && a.last_day && !a.certificate ? (["cancel"] as const) : []),
            ...(enrols && present && a.status === "former" ? (["readmit"] as const) : []),
          ];
          return (
            <li key={a.id} className="work">
              <div>
                <h3>
                  {a.school_name} <Status value={a.status} />
                </h3>
              </div>
              {a.other_school ? (
                <p className="hint">{t("students.otherSchool")}</p>
              ) : (
                <Details
                  items={[
                    [t("students.number"), a.number ?? ""],
                    [t("academics.campus"), campuses.find((c) => c.id === a.campus_id)?.name ?? ""],
                    [t("students.joinedOn"), dates.date(a.joined_on)],
                    ...(a.house_id ? ([[t("students.house"), houses.find((h) => h.id === a.house_id)?.name ?? ""]] as [string, string][]) : []),
                    ...(a.last_day
                      ? ([
                          [t("students.lastDay"), dates.date(a.last_day)],
                          [t("students.leavingReason"), t(`students.reasons.${a.leaving_reason ?? "other"}`)],
                          ...(a.leaving_note ? [[t("students.note"), a.leaving_note]] : []),
                        ] as [string, string][])
                      : []),
                    ...(a.certificate
                      ? ([
                          [
                            t("students.certificate"),
                            t("students.certificateIssued", { number: a.certificate.number, date: dates.date(a.certificate.issued_on) }),
                          ],
                        ] as [string, string][])
                      : []),
                  ]}
                />
              )}
              {buttons.length > 0 && (
                <div className="actions">
                  {buttons.map((kind) => (
                    <Button key={kind} onPress={() => setAsking({ kind, admission: a })}>
                      {t(`students.actions.${kind}`)}
                    </Button>
                  ))}
                </div>
              )}
            </li>
          );
        })}
      </ul>
      {asking?.kind === "edit" && <EditAdmission student={student} admission={asking.admission} onClose={close} />}
      {asking?.kind === "leave" && <Leave student={student} admission={asking.admission} onClose={close} />}
      {asking?.kind === "cancel" && <CancelLeaving student={student} admission={asking.admission} onClose={close} />}
      {asking?.kind === "readmit" && <Join student={student} admission={asking.admission} onClose={close} />}
      {asking?.kind === "transfer" && <Join student={student} admission={asking.admission} transfer onClose={close} />}
      {asking?.kind === "certificate" && <Certificate student={student} admission={asking.admission} onClose={close} />}
    </Section>
  );
}

/** Campuses where the person may receive a student: of this school, or of the other schools. */
function useCampuses(schoolId: string | undefined, same: boolean) {
  const { can } = usePermissions();
  return (useSchools().data ?? [])
    .filter((s) => s.status === "active" && (s.id === schoolId) === same)
    .flatMap((s) =>
      s.campuses
        .filter((c) => c.status === "active" && can("student.enrol", s.id, c.id))
        .map((c) => ({ value: c.id, label: `${s.name}, ${c.name}` })),
    );
}

const done = (success: string, onDone: () => void) => ({ refresh: [STUDENTS], success, onDone });

function EditAdmission({ admission, onClose }: Props) {
  const { t } = useTranslation();
  const houses = (useHouses(admission.school_id).data ?? []).filter((h) => h.status === "active" || h.id === admission.house_id);
  const save = useAction(
    (v: Record<string, string>, version: number) =>
      send(
        api.PATCH("/admissions/{admission_id}", {
          params: { path: { admission_id: admission.id } },
          body: {
            version,
            number: v.number,
            joined_on: v.joined_on,
            ...(houses.length ? { house_id: v.house_id || null } : {}),
            ...(v.reason ? { reason: v.reason } : {}),
          } as never,
        }),
      ),
    done(t("students.saved"), onClose),
  );
  const version = useSeenVersion(admission.version, save.error);
  return (
    <Dialog title={t("students.actions.edit")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v, version)}>
        <TextField name="number" label={t("students.number")} defaultValue={admission.number ?? ""} isRequired maxLength={30} />
        <TextField name="joined_on" type="date" label={t("students.joinedOn")} defaultValue={admission.joined_on} isRequired />
        {houses.length > 0 && (
          <SelectField
            name="house_id"
            label={t("students.house")}
            defaultValue={admission.house_id ?? ""}
            options={[{ value: "", label: t("students.noHouse") }, ...houses.map((h) => ({ value: h.id, label: h.name }))]}
          />
        )}
        <TextField name="reason" label={t("common.reason")} hint={t("students.numberReason")} minLength={3} maxLength={500} />
        <Buttons action={t("students.saveAdmission")} pending={save.pending} onClose={onClose} />
      </Form>
    </Dialog>
  );
}

function Buttons({ action, pending, onClose }: { action: string; pending: boolean; onClose: () => void }) {
  const { t } = useTranslation();
  return (
    <div className="actions">
      <Button type="submit" kind="primary" isPending={pending}>
        {action}
      </Button>
      <Button onPress={onClose}>{t("common.cancel")}</Button>
    </div>
  );
}

export function ReasonField({ name = "reason" }: { name?: string }) {
  const { t } = useTranslation();
  return (
    <SelectField
      name={name}
      label={t("students.leavingReason")}
      options={REASONS.map((r) => ({ value: r, label: t(`students.reasons.${r}`) }))}
    />
  );
}

function Leave({ student, admission, onClose }: Props) {
  const { t } = useTranslation();
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/admissions/{admission_id}/leaving", {
          params: { path: { admission_id: admission.id } },
          body: {
            version: admission.version,
            last_day: v.last_day ?? "",
            reason: v.reason as (typeof REASONS)[number],
            note: optional(v.note),
          },
        }),
      ),
    done(t("students.leavingSaved"), onClose),
  );
  return (
    <Dialog title={t("students.actions.leave")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <p>{t("students.leavingText", { name: student.full_name })}</p>
        <TextField name="last_day" type="date" label={t("students.lastDay")} defaultValue={today()} isRequired />
        <ReasonField />
        <TextField name="note" label={t("students.note")} minLength={3} maxLength={500} />
        <Buttons action={t("students.actions.leave")} pending={save.pending} onClose={onClose} />
      </Form>
    </Dialog>
  );
}

function CancelLeaving({ admission, onClose }: Props) {
  const { t } = useTranslation();
  const save = useAction(
    (reason: string) =>
      send(
        api.POST("/admissions/{admission_id}/leaving/cancel", {
          params: { path: { admission_id: admission.id } },
          body: { version: admission.version, reason },
        }),
      ),
    done(t("students.leavingCancelled"), onClose),
  );
  return (
    <ConfirmDialog
      title={t("students.actions.cancel")}
      action={t("students.actions.cancel")}
      askReason
      pending={save.pending}
      error={save.error}
      onConfirm={(reason) => void save.run(reason)}
      onClose={onClose}
    >
      {t("students.cancelText")}
    </ConfirmDialog>
  );
}

/** A new admission: for a former student who returns, or at another school of the organization. */
function Join({ student, admission, transfer = false, onClose }: Props & { transfer?: boolean }) {
  const { t } = useTranslation();
  const campuses = useCampuses(admission.school_id, !transfer);
  const params = { path: { student_id: student.id } };
  const save = useAction(
    (v: Record<string, string>) => {
      const joining = {
        campus_id: v.campus_id ?? "",
        joined_on: v.joined_on ?? "",
        admission_number: optional(v.admission_number),
      };
      return send(
        transfer
          ? api.POST("/students/{student_id}/transfer", {
              params,
              body: { version: admission.version, last_day: v.last_day ?? "", ...joining },
            })
          : api.POST("/students/{student_id}/admissions", { params, body: joining }),
      );
    },
    done(t(transfer ? "students.transferred" : "students.readmitted"), onClose),
  );
  const title = t(transfer ? "students.actions.transfer" : "students.actions.readmit");
  return (
    <Dialog title={title} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <Notice>{t(transfer ? "students.transferText" : "students.readmitText", { school: admission.school_name })}</Notice>
        {transfer && <TextField name="last_day" type="date" label={t("students.lastDayHere")} isRequired />}
        <SelectField
          name="campus_id"
          label={t("academics.campus")}
          required
          defaultValue={campuses.length === 1 ? campuses[0]?.value : ""}
          options={[{ value: "", label: t("academics.chooseCampus") }, ...campuses]}
        />
        <TextField name="joined_on" type="date" label={t("students.joinedOn")} defaultValue={today()} isRequired />
        <TextField name="admission_number" label={t("students.newNumber")} hint={t("students.newNumberHint")} maxLength={30} />
        <Buttons action={title} pending={save.pending} onClose={onClose} />
      </Form>
    </Dialog>
  );
}

function Certificate({ student, admission, onClose }: Props) {
  const { t } = useTranslation();
  const restricted = student.can.includes("see_restricted");
  const documents = (useDocuments(student.id, restricted).data ?? []).filter((d) => d.admission_id === admission.id);
  const now = admission.certificate;
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.PUT("/admissions/{admission_id}/transfer-certificate", {
          params: { path: { admission_id: admission.id } },
          body: {
            version: admission.version,
            number: v.number ?? "",
            issued_on: v.issued_on ?? "",
            ...(restricted ? { document_id: v.document_id || null } : {}),
            ...(v.reason ? { reason: v.reason } : {}),
          },
        }),
      ),
    done(t("students.certificateSaved"), onClose),
  );
  return (
    <Dialog title={t("students.actions.certificate")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <p>{t("students.certificateText")}</p>
        <TextField name="number" label={t("students.certificateNumber")} defaultValue={now?.number ?? ""} isRequired maxLength={30} />
        <TextField name="issued_on" type="date" label={t("students.issuedOn")} defaultValue={now?.issued_on ?? today()} isRequired />
        {restricted && (
          <SelectField
            name="document_id"
            label={t("students.certificateCopy")}
            hint={t("students.certificateCopyHint")}
            defaultValue={now?.document_id ?? ""}
            key={documents.length}
            options={[{ value: "", label: t("students.noCopy") }, ...documents.map((d) => ({ value: d.id, label: d.name }))]}
          />
        )}
        {now && <TextField name="reason" label={t("common.reason")} hint={t("common.reasonHint")} isRequired minLength={3} maxLength={500} />}
        <Buttons action={t("students.saveCertificate")} pending={save.pending} onClose={onClose} />
      </Form>
    </Dialog>
  );
}
