import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";

import { type AcademicYear, api, type Place, type SchoolSection, send, type StudentSummary } from "../../api/client";
import { useAction } from "../../app/actions";
import { today, useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  CheckField,
  Dialog,
  EmptyState,
  FieldGroup,
  Form,
  LinkButton,
  Notice,
  Page,
  SelectField,
  TextField,
} from "../../components";
import { Loaded, useYear, useYears } from "../academics/data";
import { ChoicesDialog, MoveForm, useSeatWarning } from "./PlaceForms";
import { Photo, STUDENTS, useBirthday, useHouses, useRecords, useSection, useSectionName } from "./data";

/** The list of one section. A teacher sees only the students they teach today. */
export function SectionStudents() {
  const { id = "" } = useParams();
  return <Loaded query={useSection(id)}>{(section) => <InYear section={section} />}</Loaded>;
}

function InYear({ section }: { section: SchoolSection }) {
  return <Loaded query={useYear(section.year_id)}>{(year) => <List section={section} year={year} />}</Loaded>;
}

type Asking = "enrol" | "numbers" | "houses" | { kind: "move" | "choices" | "number"; student: StudentSummary; place: Place } | null;

function List({ section, year }: { section: SchoolSection; year: AcademicYear }) {
  const { t } = useTranslation();
  const dates = useDates();
  const birthday = useBirthday();
  const name = useSectionName();
  const { can } = usePermissions();
  const [on, setOn] = useState("");
  const [asking, setAsking] = useState<Asking>(null);
  const scope = [year.school_id, section.campus_id] as const;
  const everyone = can("student.view_all", ...scope);
  const enrols = can("student.enrol", ...scope) && year.status !== "closed" && section.status === "active";
  const manages = can("student.manage", ...scope) && year.status !== "closed";
  const houses = (useHouses(year.school_id).data ?? []).filter((h) => h.status === "active");
  const next = useYears(year.school_id).data?.filter((y) => y.starts_on > year.starts_on && y.status !== "closed").at(-1);
  const list = useRecords(["section", section.id, on], () =>
    send(
      api.GET("/sections/{section_id}/students", {
        params: { path: { section_id: section.id }, query: on ? { on } : {} },
      }),
    ),
  );
  const close = () => setAsking(null);
  const title = name({ class_name: section.class_name, section_name: section.name });
  return (
    <Page
      title={title}
      actions={
        <>
          {can("portal.view", ...scope) && <LinkButton to={`/students/sections/${section.id}/portal`}>{t("portalAccess.title")}</LinkButton>}
          <LinkButton to={`/academics/sections/${section.id}`}>{t("students.backToSection")}</LinkButton>
        </>
      }
    >
      {everyone && (
        <form
          className="filters"
          onSubmit={(e) => {
            e.preventDefault();
            setOn((new FormData(e.currentTarget).get("on") as string) || "");
          }}
        >
          <TextField name="on" type="date" label={t("students.onDate")} defaultValue={on} />
          <Button type="submit">{t("students.showDate")}</Button>
        </form>
      )}
      {(enrols || manages) && (
        <div className="actions">
          {enrols && (
            <Button kind="primary" onPress={() => setAsking("enrol")}>
              {t("students.enrol")}
            </Button>
          )}
          {enrols && <Button onPress={() => setAsking("numbers")}>{t("students.giveNumbers")}</Button>}
          {manages && houses.length > 0 && <Button onPress={() => setAsking("houses")}>{t("students.houses.share")}</Button>}
          {can("student.enrol", ...scope) && next && (
            <LinkButton to={`/students/sections/${section.id}/promotion?to=${next.id}`}>{t("students.promotion.title")}</LinkButton>
          )}
        </div>
      )}
      <Loaded query={list}>
        {(found) => (
          <>
            <p>
              {found.capacity
                ? t("students.countOfSeats", { count: found.students.length, seats: found.capacity, date: dates.date(found.on) })
                : t("students.count", { count: found.students.length, date: dates.date(found.on) })}
            </p>
            {found.needs_choices > 0 && <Notice>{t("students.needChoices", { count: found.needs_choices })}</Notice>}
            {!found.students.length && <EmptyState>{t(everyone ? "students.emptySection" : "students.noneTaught")}</EmptyState>}
            <ul className="plain">
              {found.students.map((s) => (
                <li key={s.id}>
                  <span className="person">
                    <Photo student={s} />
                    <span>
                      {s.place?.roll_number && `${s.place.roll_number}. `}
                      <Link to={`/students/${s.id}`}>{s.full_name}</Link>
                      <span className="hint">
                        {[
                          s.admission_number,
                          s.house_name,
                          s.birthday && t("students.birthdayOn", { date: birthday(s.birthday) }),
                        ]
                          .filter(Boolean)
                          .join(", ")}
                      </span>
                      {s.main_contact && (
                        <span className="hint">
                          {s.main_contact.full_name} <span dir="ltr">{s.main_contact.phone}</span>
                        </span>
                      )}
                    </span>
                  </span>
                  {enrols && s.place && s.place.ends_on >= today() && (
                    <span className="actions">
                      {(["choices", "number", "move"] as const).map((kind) => (
                        <Button
                          key={kind}
                          kind="quiet"
                          aria-label={t(`students.${kind}For`, { name: s.full_name })}
                          onPress={() => s.place && setAsking({ kind, student: s, place: s.place })}
                        >
                          {t(kind === "move" ? "students.move" : kind === "number" ? "students.roll" : "students.choices")}
                        </Button>
                      ))}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          </>
        )}
      </Loaded>
      {asking === "enrol" && <Enrol section={section} year={year} onClose={close} />}
      {asking === "numbers" && <GiveNumbers section={section} onClose={close} />}
      {asking === "houses" && <ShareHouses section={section} onClose={close} />}
      {typeof asking === "object" && asking?.kind === "move" && (
        <MoveForm place={asking.place} schoolId={year.school_id} name={asking.student.full_name} onClose={close} />
      )}
      {typeof asking === "object" && asking?.kind === "choices" && (
        <ChoicesDialog place={asking.place} changes title={asking.student.full_name} onClose={close} />
      )}
      {typeof asking === "object" && asking?.kind === "number" && (
        <RollNumber place={asking.place} name={asking.student.full_name} onClose={close} />
      )}
    </Page>
  );
}

/** Students of the campus who have no place in the year yet. */
function Enrol({ section, year, onClose }: { section: SchoolSection; year: AcademicYear; onClose: () => void }) {
  const { t } = useTranslation();
  const [chosen, setChosen] = useState<readonly string[]>([]);
  const query = useRecords(["unplaced", year.id, section.campus_id], () =>
    send(
      api.POST("/students/search", {
        body: { campus_id: section.campus_id, year_id: year.id, without_place: true, status: "present", limit: 100 },
      }),
    ),
  );
  const save = useAction(
    (starts_on: string, over_capacity: boolean) =>
      send(
        api.POST("/sections/{section_id}/students", {
          params: { path: { section_id: section.id } },
          body: { student_ids: [...chosen], starts_on, over_capacity },
        }),
      ),
    { refresh: [STUDENTS], success: t("students.placed"), onDone: onClose },
  );
  const seats = useSeatWarning(save.error?.code);
  const first = today() < year.starts_on ? year.starts_on : today() > year.ends_on ? year.ends_on : today();
  return (
    <Dialog title={t("students.enrol")} onClose={onClose}>
      <Loaded query={query}>
        {(found) =>
          found.items.length ? (
            <Form error={save.error} onSubmit={(v) => void save.run(v.starts_on ?? "", seats.full)}>
              {seats.notice}
              <FieldGroup legend={t("students.withoutPlace")} errorName="student_ids" columns={false}>
                {found.items.map((s) => (
                  <CheckField
                    key={s.id}
                    label={s.full_name}
                    hint={s.admission_number}
                    isSelected={chosen.includes(s.id)}
                    onChange={(on) => setChosen(on ? [...chosen, s.id] : chosen.filter((x) => x !== s.id))}
                  />
                ))}
              </FieldGroup>
              {found.next_cursor && <p className="hint">{t("students.moreUnplaced")}</p>}
              <TextField name="starts_on" type="date" label={t("students.from")} defaultValue={first} isRequired />
              <div className="actions">
                <Button type="submit" kind="primary" isPending={save.pending} isDisabled={!chosen.length}>
                  {t("students.enrolCount", { count: chosen.length })}
                </Button>
                <Button onPress={onClose}>{t("common.cancel")}</Button>
              </div>
            </Form>
          ) : (
            <>
              <EmptyState>{t("students.allPlaced")}</EmptyState>
              <div className="actions">
                <Button onPress={onClose}>{t("common.cancel")}</Button>
              </div>
            </>
          )
        }
      </Loaded>
    </Dialog>
  );
}

function GiveNumbers({ section, onClose }: { section: SchoolSection; onClose: () => void }) {
  const { t } = useTranslation();
  const save = useAction(
    (order: "name" | "admission_number") =>
      send(
        api.POST("/sections/{section_id}/roll-numbers", {
          params: { path: { section_id: section.id } },
          body: { order, preview: false },
        }),
      ),
    { refresh: [STUDENTS], success: t("students.numbersGiven"), onDone: onClose },
  );
  return (
    <Dialog title={t("students.giveNumbers")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v.order as "name")}>
        <p>{t("students.numbersText")}</p>
        <SelectField
          name="order"
          label={t("students.order")}
          options={[
            { value: "name", label: t("students.byName") },
            { value: "admission_number", label: t("students.byNumber") },
          ]}
        />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("students.giveNumbers")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function RollNumber({ place, name, onClose }: { place: Place; name: string; onClose: () => void }) {
  const { t } = useTranslation();
  const save = useAction(
    (value: string) =>
      send(
        api.PATCH("/enrolments/{enrolment_id}", {
          params: { path: { enrolment_id: place.id } },
          body: { version: place.version, roll_number: value ? Number(value) : null },
        }),
      ),
    { refresh: [STUDENTS], success: t("students.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t("students.numberFor", { name })} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v.roll_number ?? "")}>
        <TextField
          name="roll_number"
          label={t("students.roll")}
          inputMode="numeric"
          pattern="[0-9]*"
          maxLength={4}
          defaultValue={place.roll_number?.toString() ?? ""}
          autoFocus
        />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("students.saveNumber")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function ShareHouses({ section, onClose }: { section: SchoolSection; onClose: () => void }) {
  const { t } = useTranslation();
  const save = useAction(
    (keep_existing: boolean) =>
      send(
        api.POST("/sections/{section_id}/houses", {
          params: { path: { section_id: section.id } },
          body: { keep_existing, preview: false },
        }),
      ),
    { refresh: [STUDENTS], success: t("students.houses.shared"), onDone: onClose },
  );
  return (
    <Dialog title={t("students.houses.share")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v.keep === "on")}>
        <p>{t("students.houses.shareText")}</p>
        <CheckField name="keep" label={t("students.houses.keep")} defaultSelected />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("students.houses.share")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
