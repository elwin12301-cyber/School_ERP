import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type Place, send, type Student } from "../../api/client";
import { useAction } from "../../app/actions";
import { today, useDates } from "../../app/dates";
import {
  Button,
  CheckField,
  ConfirmDialog,
  Dialog,
  EmptyState,
  FieldGroup,
  Form,
  Notice,
  Section,
  SelectField,
  TextField,
} from "../../components";
import { Loaded, useYears } from "../academics/data";
import { SectionChoice, STUDENTS, useRecords, useSectionName } from "./data";

type Asking = { kind: "give" } | { kind: "move" | "choices" | "remove"; place: Place } | null;

/** Where the student is and was, and subject choices. */
export function Places({ student, changes }: { student: Student; changes: boolean }) {
  const { t } = useTranslation();
  const dates = useDates();
  const name = useSectionName();
  const [asking, setAsking] = useState<Asking>(null);
  const admission = student.admissions.find((a) => !a.other_school);
  const years = useYears(admission?.school_id);
  const open = (place: Place) => years.data?.some((y) => y.id === place.year_id && y.status !== "closed");
  const close = () => setAsking(null);
  return (
    <Section title={t("students.places")}>
      {!student.places.length && <EmptyState>{t("students.noPlaces")}</EmptyState>}
      <ul className="plain">
        {student.places.map((place) => (
          <li key={place.id}>
            <span>
              {name(place)}
              <span className="hint">
                {place.year_name}, {dates.range(place.starts_on, place.ends_on)}
              </span>
            </span>
            {open(place) && place.ends_on >= today() && (
              <span className="actions">
                <Button aria-label={t("students.choicesNamed", { name: name(place) })} onPress={() => setAsking({ kind: "choices", place })}>
                  {t("students.choices")}
                </Button>
                {changes && place.starts_on <= today() && (
                  <Button aria-label={t("students.moveNamed", { name: name(place) })} onPress={() => setAsking({ kind: "move", place })}>
                    {t("students.move")}
                  </Button>
                )}
                {changes && place.starts_on >= today() && (
                  <Button
                    kind="quiet"
                    aria-label={t("students.removePlaceNamed", { name: name(place) })}
                    onPress={() => setAsking({ kind: "remove", place })}
                  >
                    {t("common.remove")}
                  </Button>
                )}
              </span>
            )}
          </li>
        ))}
      </ul>
      {changes && admission && student.status !== "former" && (
        <div>
          <Button onPress={() => setAsking({ kind: "give" })}>{t("students.givePlace")}</Button>
        </div>
      )}
      {asking?.kind === "give" && admission && (
        <GivePlace student={student} schoolId={admission.school_id} joinedOn={admission.joined_on} onClose={close} />
      )}
      {asking?.kind === "move" && admission && (
        <MoveForm place={asking.place} schoolId={admission.school_id} name={student.full_name} onClose={close} />
      )}
      {asking?.kind === "choices" && <ChoicesDialog place={asking.place} changes={changes} onClose={close} />}
      {asking?.kind === "remove" && <RemovePlace place={asking.place} onClose={close} />}
    </Section>
  );
}

/** The first refusal for lack of seats is a warning. Saving again accepts it. */
export function useSeatWarning(code: string | undefined) {
  const { t } = useTranslation();
  const full = code === "section_full";
  return { full, notice: full ? <Notice>{t("students.sectionFull")}</Notice> : null };
}

type GiveProps = { student: Student; schoolId: string; joinedOn: string; onClose: () => void };

function GivePlace({ student, schoolId, joinedOn, onClose }: GiveProps) {
  const { t } = useTranslation();
  const save = useAction(
    (v: Record<string, string>, over_capacity: boolean) =>
      send(
        api.POST("/sections/{section_id}/students", {
          params: { path: { section_id: v.section_id ?? "" } },
          body: { student_ids: [student.id], starts_on: v.starts_on ?? "", over_capacity },
        }),
      ),
    { refresh: [STUDENTS], success: t("students.placed"), onDone: onClose },
  );
  const seats = useSeatWarning(save.error?.code);
  return (
    <Dialog title={t("students.givePlace")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v, seats.full)}>
        {seats.notice}
        <SectionChoice schoolId={schoolId} required />
        <TextField name="starts_on" type="date" label={t("students.from")} defaultValue={joinedOn > today() ? joinedOn : today()} isRequired />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("students.givePlace")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

type MoveProps = { place: Place; schoolId: string; name: string; onClose: () => void };

export function MoveForm({ place, schoolId, name, onClose }: MoveProps) {
  const { t } = useTranslation();
  const sectionName = useSectionName();
  const save = useAction(
    (v: Record<string, string>, over_capacity: boolean) =>
      send(
        api.POST("/enrolments/{enrolment_id}/move", {
          params: { path: { enrolment_id: place.id } },
          body: { version: place.version, section_id: v.section_id ?? "", starts_on: v.starts_on ?? "", over_capacity },
        }),
      ),
    { refresh: [STUDENTS], success: t("students.moved"), onDone: onClose },
  );
  const seats = useSeatWarning(save.error?.code);
  return (
    <Dialog title={t("students.moveTitle", { name })} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v, seats.full)}>
        {seats.notice}
        <p>{t("students.moveText", { section: sectionName(place) })}</p>
        <SectionChoice schoolId={schoolId} yearId={place.year_id} without={place.section_id} required />
        <TextField name="starts_on" type="date" label={t("students.from")} hint={t("students.moveHint")} defaultValue={today()} isRequired />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("students.move")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function RemovePlace({ place, onClose }: { place: Place; onClose: () => void }) {
  const { t } = useTranslation();
  const remove = useAction(
    () => send(api.DELETE("/enrolments/{enrolment_id}", { params: { path: { enrolment_id: place.id } } })),
    { refresh: [STUDENTS], success: t("students.placeRemoved"), onDone: onClose },
  );
  return (
    <ConfirmDialog
      title={t("students.removePlace")}
      action={t("common.remove")}
      pending={remove.pending}
      error={remove.error}
      onConfirm={() => void remove.run()}
      onClose={onClose}
    >
      {t("students.removePlaceText")}
    </ConfirmDialog>
  );
}

type ChoicesProps = { place: Place; changes: boolean; title?: string; onClose: () => void };

export function ChoicesDialog({ place, changes, title, onClose }: ChoicesProps) {
  const { t } = useTranslation();
  const params = { path: { enrolment_id: place.id } };
  const query = useRecords(["choices", place.id], () => send(api.GET("/enrolments/{enrolment_id}/choices", { params })));
  const save = useAction(
    (v: Record<string, string>, ids: string[], version: number) =>
      send(
        api.PUT("/enrolments/{enrolment_id}/choices", {
          params,
          body: { version, combination_id: v.combination_id || null, class_subject_ids: ids },
        }),
      ),
    { refresh: [STUDENTS], success: t("students.choicesSaved"), onDone: onClose },
  );
  return (
    <Dialog title={title ?? t("students.choices")} onClose={onClose}>
      <Loaded query={query}>
        {(found) => {
          const { combinations, optional_subjects: optional } = found.offered;
          const nothing = !combinations.length && !optional.length;
          return (
            <Form
              error={save.error}
              onSubmit={(v) =>
                void save.run(v, optional.filter((s) => v[`subject.${s.id}`] === "on").map((s) => s.id), found.version)
              }
            >
              <p>{found.subjects.length ? t("students.takes", { subjects: found.subjects.join(", ") }) : t("students.takesNone")}</p>
              {nothing && <p>{t("students.nothingToChoose")}</p>}
              {changes && combinations.length > 0 && (
                <SelectField
                  name="combination_id"
                  label={t("students.combination")}
                  defaultValue={found.combination_id ?? ""}
                  options={[{ value: "", label: t("students.noCombination") }, ...combinations.map((c) => ({ value: c.id, label: c.name }))]}
                />
              )}
              {changes && optional.length > 0 && (
                <FieldGroup legend={t("students.optionalSubjects")} errorName="class_subject_ids">
                  {optional.map((s) => (
                    <CheckField key={s.id} name={`subject.${s.id}`} label={s.name} defaultSelected={found.class_subject_ids.includes(s.id)} />
                  ))}
                </FieldGroup>
              )}
              <div className="actions">
                {changes && !nothing && (
                  <Button type="submit" kind="primary" isPending={save.pending}>
                    {t("students.saveChoices")}
                  </Button>
                )}
                <Button onPress={onClose}>{t("common.cancel")}</Button>
              </div>
            </Form>
          );
        }}
      </Loaded>
    </Dialog>
  );
}
