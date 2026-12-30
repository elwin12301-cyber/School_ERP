import { useTranslation } from "react-i18next";

import { api, type Campus, type SchoolSection, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, ChangedNotice, Dialog, Form, SelectField, Status, TextField } from "../../components";
import { ACADEMICS, listed, useSeenVersion } from "./data";

const number = (value: string | undefined) => (value ? Number(value) : null);

type AddProps = { yearId: string; classId: string; campuses: Campus[]; onClose: () => void };

/** Adds one or several sections that share the same details. */
export function AddSections({ yearId, classId, campuses, onClose }: AddProps) {
  const { t } = useTranslation();
  const add = useAction(
    async (v: Record<string, string>) => {
      const details = { capacity: number(v["sections.0.capacity"]), medium: v["sections.0.medium"] || null };
      const names = listed(v.names);
      const body = {
        class_id: classId,
        campus_id: v.campus_id || (campuses[0]?.id ?? ""),
        sections: (names.length ? names : [null]).map((name) => ({ name, ...details })),
      };
      await send(api.POST("/academic-years/{year_id}/sections", { params: { path: { year_id: yearId } }, body }));
    },
    { refresh: [ACADEMICS], success: t("academics.sectionsAdded"), onDone: onClose },
  );
  return (
    <Dialog title={t("academics.addSections")} onClose={onClose}>
      <Form error={add.error} onSubmit={(v) => void add.run(v)}>
        {campuses.length > 1 && (
          <SelectField
            name="campus_id"
            label={t("academics.campus")}
            required
            defaultValue=""
            options={[
              { value: "", label: t("academics.chooseCampus") },
              ...campuses.map((c) => ({ value: c.id, label: c.name })),
            ]}
          />
        )}
        <TextField name="names" label={t("academics.sectionNames")} hint={t("academics.sectionNamesHint")} autoFocus />
        <CapacityAndMedium prefix="sections.0." />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={add.pending}>
            {t("academics.addSections")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function CapacityAndMedium({ prefix = "", section }: { prefix?: string; section?: SchoolSection }) {
  const { t } = useTranslation();
  return (
    <>
      <TextField
        name={`${prefix}capacity`}
        label={t("academics.capacity")}
        hint={t("academics.capacityHint")}
        inputMode="numeric"
        pattern="[0-9]*"
        maxLength={3}
        defaultValue={section?.capacity?.toString()}
      />
      <TextField
        name={`${prefix}medium`}
        label={t("academics.medium")}
        hint={t("academics.mediumHint")}
        maxLength={50}
        defaultValue={section?.medium ?? ""}
      />
    </>
  );
}

type EditProps = { section: SchoolSection; onClose: () => void; onDeleted: () => void };

export function EditSection({ section, onClose, onDeleted }: EditProps) {
  const { t } = useTranslation();
  const params = { path: { section_id: section.id } };
  const options = { refresh: [ACADEMICS], success: t("academics.sectionSaved"), onDone: onClose };
  const change = useAction(
    async (
      body: Partial<Pick<SchoolSection, "name" | "capacity" | "medium" | "room" | "status">>,
      version: number,
    ) => {
      await send(api.PATCH("/sections/{section_id}", { params, body: { ...body, version } }));
    },
    options,
  );
  const remove = useAction(
    async () => {
      await send(api.DELETE("/sections/{section_id}", { params }));
      onDeleted();
    },
    { ...options, success: t("academics.sectionDeleted") },
  );
  const version = useSeenVersion(section.version, change.error);
  const other = section.status === "active" ? "inactive" : "active";
  return (
    <Dialog title={t("academics.editSection")} onClose={onClose}>
      <ChangedNotice
        error={change.error}
        refresh={ACADEMICS}
        items={[
          [t("academics.sectionName"), section.name ?? t("academics.unnamed")],
          [t("academics.capacity"), section.capacity ?? t("academics.notSet")],
          [t("academics.medium"), section.medium ?? t("academics.notSet")],
          [t("academics.room"), section.room ?? t("academics.notSet")],
          [t("users.status"), <Status value={section.status} />],
        ]}
      />
      <Form
        error={change.error ?? remove.error}
        onSubmit={(v) =>
          void change.run(
            { name: v.name || null, capacity: number(v.capacity), medium: v.medium || null, room: v.room || null },
            version,
          )
        }
      >
        <TextField name="name" label={t("academics.sectionName")} defaultValue={section.name ?? ""} maxLength={50} autoFocus />
        <CapacityAndMedium section={section} />
        <TextField name="room" label={t("academics.room")} defaultValue={section.room ?? ""} maxLength={50} />
        <p className="hint">{t("academics.inactiveHint")}</p>
        <div className="actions">
          <Button type="submit" kind="primary" isPending={change.pending}>
            {t("academics.saveSection")}
          </Button>
          <Button isPending={change.pending} onPress={() => void change.run({ status: other }, version)}>
            {t(other === "inactive" ? "academics.deactivate" : "academics.activate")}
          </Button>
          <Button kind="quiet" isPending={remove.pending} onPress={() => void remove.run()}>
            {t("academics.deleteSection")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
