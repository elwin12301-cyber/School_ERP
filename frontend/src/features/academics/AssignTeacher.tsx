import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type AcademicYear, api, type SchoolSection, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { today } from "../../app/dates";
import { Button, Dialog, Form, SelectField, TextField } from "../../components";
import { ACADEMICS, useAcademic } from "./data";
import type { Work } from "./SectionPage";

type Props = { section: SchoolSection; year: AcademicYear; work: Work; onClose: () => void };

export function AssignTeacher({ section, year, work, onClose }: Props) {
  const { t } = useTranslation();
  const [search, setSearch] = useState("");
  const [person, setPerson] = useState("");
  const staff = useAcademic(["staff", section.campus_id, search], () =>
    send(
      api.GET("/campuses/{campus_id}/assignable-staff", {
        params: { path: { campus_id: section.campus_id }, query: search ? { q: search } : {} },
      }),
    ),
  );
  const assign = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/sections/{section_id}/teachers", {
          params: { path: { section_id: section.id } },
          body: { user_id: v.user_id ?? "", starts_on: v.starts_on ?? "", class_subject_id: work.id },
        }),
      ),
    { refresh: [ACADEMICS], success: t("academics.assigned"), onDone: onClose },
  );
  const found = staff.data ?? [];
  const first = [year.starts_on, today(), year.ends_on].sort()[1];
  return (
    <Dialog title={t("academics.assignNamed", { work: work.name })} onClose={onClose}>
      <Form error={assign.error} onSubmit={(v) => void assign.run(v)}>
        <TextField
          type="search"
          label={t("academics.findStaff")}
          hint={t("academics.findStaffHint")}
          value={search}
          onChange={setSearch}
          maxLength={100}
          autoFocus
        />
        <SelectField
          name="user_id"
          label={t("academics.teacher")}
          required
          value={found.some((p) => p.id === person) ? person : ""}
          onChange={(e) => setPerson(e.target.value)}
          options={[
            { value: "", label: t(found.length || staff.isPending ? "academics.chooseTeacher" : "academics.nobodyFound") },
            ...found.map((p) => ({
              value: p.id,
              label: t("academics.personWithUsername", { name: p.full_name, username: p.username }),
            })),
          ]}
        />
        <TextField
          name="starts_on"
          type="date"
          label={t("academics.firstDay")}
          hint={work.id ? undefined : t("academics.replaceHint")}
          defaultValue={first}
          isRequired
        />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={assign.pending}>
            {t("academics.assign")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
