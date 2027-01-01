import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, send, type StudentSearch, type StudentSummary } from "../../api/client";
import { useAction } from "../../app/actions";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  CheckField,
  Dialog,
  FieldGroup,
  Form,
  LinkButton,
  Page,
  SelectField,
  Status,
  Table,
  TextField,
  usePages,
} from "../../components";
import { useClasses, usualYear, useYears } from "../academics/data";
import { Photo, saveFile, SchoolChoice, STUDENTS, usePlaceText, useStudentSchools } from "./data";

const COLUMNS = [
  "admission_number", "class", "section", "roll_number", "status", "joined_on", "house", "born_on", "gender",
  "mother_tongue", "nationality", "previous_school", "address", "guardians",
] as const;
type Column = (typeof COLUMNS)[number];
const USUAL: Column[] = ["admission_number", "class", "section", "roll_number"];

export function StudentsPage() {
  const { t } = useTranslation();
  const { canAnywhere } = usePermissions();
  const placeText = usePlaceText();
  const found = useStudentSchools("student.view");
  const everyone = canAnywhere("student.view_all");
  const [filters, setFilters] = useState<StudentSearch>({ status: "present", limit: 50 });
  const [exporting, setExporting] = useState(false);
  const wanted = { ...filters, school_id: found.schools.length > 1 ? found.school?.id : undefined };
  const pages = usePages([STUDENTS, "search", wanted], (cursor) =>
    send(api.POST("/students/search", { body: { ...wanted, cursor } })),
  );
  const contacts = canAnywhere("student.view_contacts");
  return (
    <Page
      title={t("students.title")}
      actions={
        <>
          {canAnywhere("student.manage") && (
            <LinkButton to="/students/new" kind="primary">
              {t("students.add")}
            </LinkButton>
          )}
          {canAnywhere("student.import") && <LinkButton to="/students/import">{t("students.import.title")}</LinkButton>}
          {canAnywhere("portal.manage") && <LinkButton to="/students/portal-notice">{t("portalAccess.notice.title")}</LinkButton>}
          {canAnywhere("student.settings") && (
            <LinkButton to="/students/settings">{t("students.settings.title")}</LinkButton>
          )}
        </>
      }
    >
      <SchoolChoice found={found} />
      <Filters schoolId={found.school?.id} everyone={everyone} contacts={contacts} onSearch={setFilters} />
      <Table
        label={t("students.title")}
        pages={pages}
        rowKey={(s) => s.id}
        empty={t(everyone ? "students.none" : "students.noneTaught")}
        columns={[
          {
            title: t("students.name"),
            cell: (s) => (
              <span className="person">
                <Photo student={s} />
                <span>
                  <Link to={`/students/${s.id}`}>{s.full_name}</Link>{" "}
                  {s.status !== "present" && <Status value={s.status} />}
                  {s.incomplete && <span className="hint">{t("students.noPhone")}</span>}
                </span>
              </span>
            ),
          },
          { title: t("students.number"), cell: (s) => s.admission_number },
          { title: t("students.classAndSection"), cell: (s) => placeText(s.place) },
          ...(contacts
            ? [
                {
                  title: t("students.mainContact"),
                  cell: (s: StudentSummary) =>
                    s.main_contact ? (
                      <>
                        {s.main_contact.full_name}
                        <span className="hint" dir="ltr">
                          {s.main_contact.phone}
                        </span>
                      </>
                    ) : (
                      ""
                    ),
                },
              ]
            : []),
        ]}
      />
      {canAnywhere("student.export") && (
        <div>
          <Button onPress={() => setExporting(true)}>{t("students.export.title")}</Button>
        </div>
      )}
      {exporting && <Download filter={wanted} onClose={() => setExporting(false)} />}
    </Page>
  );
}

type FilterProps = {
  schoolId?: string;
  everyone: boolean;
  contacts: boolean;
  onSearch: (filters: StudentSearch) => void;
};

function Filters({ schoolId, everyone, contacts, onSearch }: FilterProps) {
  const { t } = useTranslation();
  const classes = useClasses(schoolId ?? "");
  const years = useYears(schoolId);
  const year = years.data ? usualYear(years.data) : undefined;
  return (
    <form
      role="search"
      className="filters"
      onSubmit={(event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        const place = data.get("place") as string;
        onSearch({
          limit: 50,
          text: (data.get("text") as string).trim() || undefined,
          status: ((data.get("status") as string) || undefined) as StudentSearch["status"],
          ...(place === "none" ? { without_place: true, year_id: year?.id } : place ? { class_id: place } : {}),
        });
      }}
    >
      <TextField
        name="text"
        type="search"
        label={t("students.find")}
        hint={t(contacts ? "students.findHint" : "students.findHintShort")}
        minLength={2}
        maxLength={100}
      />
      {everyone && (
        <>
          <SelectField
            name="place"
            label={t("students.class")}
            options={[
              { value: "", label: t("common.any") },
              ...(classes.data ?? []).map((c) => ({ value: c.id, label: c.name })),
              ...(year ? [{ value: "none", label: t("students.withoutPlace") }] : []),
            ]}
          />
          <SelectField
            name="status"
            label={t("users.status")}
            defaultValue="present"
            options={[
              { value: "", label: t("common.any") },
              ...(["present", "former", "upcoming"] as const).map((s) => ({ value: s, label: t(`status.${s}`) })),
            ]}
          />
        </>
      )}
      <Button type="submit">{t("common.search")}</Button>
    </form>
  );
}

function Download({ filter, onClose }: { filter: StudentSearch; onClose: () => void }) {
  const { t } = useTranslation();
  const [columns, setColumns] = useState<readonly Column[]>(USUAL);
  const save = useAction(
    async () => {
      const data = await send(
        api.POST("/students/export", { body: { filter, columns: [...columns] }, parseAs: "blob" }),
      );
      saveFile(data as unknown as Blob, "student-list.xlsx");
    },
    { success: t("students.export.done"), onDone: onClose },
  );
  return (
    <Dialog title={t("students.export.title")} onClose={onClose}>
      <Form error={save.error} onSubmit={() => void save.run()}>
        <p>{t("students.export.text")}</p>
        <FieldGroup legend={t("students.export.columns")} errorName="columns">
          {COLUMNS.map((c) => (
            <CheckField
              key={c}
              label={t(`students.export.names.${c}`)}
              isSelected={columns.includes(c)}
              onChange={(on) => setColumns(on ? COLUMNS.filter((x) => x === c || columns.includes(x)) : columns.filter((x) => x !== c))}
            />
          ))}
        </FieldGroup>
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("students.export.action")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
