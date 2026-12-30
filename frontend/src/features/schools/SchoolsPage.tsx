import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type Campus, type School, send } from "../../api/client";
import { useAction, useErrorText } from "../../app/actions";
import { usePermissions } from "../../app/permissions";
import { Button, Dialog, EmptyState, Form, Loading, Notice, Page, Section, Status, TextField } from "../../components";
import { useSchools } from "./useSchools";

type Editing =
  | { kind: "school"; school?: School }
  | { kind: "campus"; school: School; campus?: Campus }
  | null;

export function SchoolsPage() {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const { can } = usePermissions();
  const schools = useSchools();
  const [editing, setEditing] = useState<Editing>(null);
  return (
    <Page
      title={t("schools.title")}
      actions={
        can("school.manage") && (
          <Button kind="primary" onPress={() => setEditing({ kind: "school" })}>
            {t("schools.add")}
          </Button>
        )
      }
    >
      {schools.isPending && <Loading />}
      {schools.error && <Notice kind="error">{errorText(schools.error)}</Notice>}
      {schools.data?.length === 0 && <EmptyState>{t("schools.none")}</EmptyState>}
      {schools.data?.map((school) => (
        <Section key={school.id} title={school.name}>
          <div className="actions">
            <Status value={school.status} />
          </div>
          {school.status === "suspended" && <Notice>{t("schools.suspended")}</Notice>}
          <ul className="plain">
            {school.campuses.map((campus) => (
              <li key={campus.id}>
                <span>
                  {campus.name} <Status value={campus.status} />
                  {campus.location && <span className="hint">{campus.location}</span>}
                </span>
                {can("campus.manage", school.id, campus.id) && (
                  <Button
                    aria-label={t("schools.editCampusNamed", { name: campus.name })}
                    onPress={() => setEditing({ kind: "campus", school, campus })}
                  >
                    {t("common.edit")}
                  </Button>
                )}
              </li>
            ))}
          </ul>
          <div className="actions">
            {can("campus.manage", school.id) && (
              <Button onPress={() => setEditing({ kind: "campus", school })}>{t("schools.addCampus")}</Button>
            )}
            {can("school.manage", school.id) && (
              <Button onPress={() => setEditing({ kind: "school", school })}>{t("schools.edit")}</Button>
            )}
          </div>
        </Section>
      ))}
      {editing?.kind === "school" && (
        <SchoolDialog school={editing.school} onClose={() => setEditing(null)} />
      )}
      {editing?.kind === "campus" && (
        <CampusDialog school={editing.school} campus={editing.campus} onClose={() => setEditing(null)} />
      )}
    </Page>
  );
}

function SchoolDialog({ school, onClose }: { school?: School; onClose: () => void }) {
  const { t } = useTranslation();
  const key = useRef(crypto.randomUUID());
  const options = { refresh: ["schools"], success: t("schools.saved"), onDone: onClose };
  const save = useAction(async (v: Record<string, string>) => {
    if (school) {
      const params = { path: { school_id: school.id } };
      await send(api.PATCH("/schools/{school_id}", { params, body: { name: v.name } }));
      return;
    }
    const body = {
      name: v.name ?? "",
      campus_name: v.campus_name ?? "",
      ...(v.campus_location ? { campus_location: v.campus_location } : {}),
    };
    const params = { header: { "Idempotency-Key": key.current } };
    await send(api.POST("/schools", { params, body }));
  }, options);
  const status = useAction(async (value: "active" | "inactive") => {
    if (!school) return;
    const params = { path: { school_id: school.id } };
    await send(api.PATCH("/schools/{school_id}", { params, body: { status: value } }));
  }, options);
  return (
    <Dialog title={t(school ? "schools.edit" : "schools.add")} onClose={onClose}>
      <Form error={save.error ?? status.error} onSubmit={(v) => void save.run(v)}>
        <TextField name="name" label={t("schools.name")} defaultValue={school?.name} isRequired maxLength={200} autoFocus />
        {!school && (
          <>
            <TextField name="campus_name" label={t("schools.firstCampus")} hint={t("schools.firstCampusHint")} isRequired maxLength={200} />
            <TextField name="campus_location" label={t("schools.location")} maxLength={300} />
          </>
        )}
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t(school ? "schools.save" : "schools.add")}
          </Button>
          {school && school.status !== "suspended" && (
            <Button
              isPending={status.pending}
              onPress={() => void status.run(school.status === "active" ? "inactive" : "active")}
            >
              {t(school.status === "active" ? "schools.close" : "schools.reopen")}
            </Button>
          )}
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
        {school?.status === "active" && <p className="hint">{t("schools.closeHint")}</p>}
      </Form>
    </Dialog>
  );
}

function CampusDialog({ school, campus, onClose }: { school: School; campus?: Campus; onClose: () => void }) {
  const { t } = useTranslation();
  const options = { refresh: ["schools"], success: t("schools.campusSaved"), onDone: onClose };
  const save = useAction(async (v: Record<string, string>) => {
    if (campus) {
      const body = { name: v.name, location: v.location || null };
      await send(api.PATCH("/campuses/{campus_id}", { params: { path: { campus_id: campus.id } }, body }));
    } else {
      const body = { name: v.name ?? "", ...(v.location ? { location: v.location } : {}) };
      const params = { path: { school_id: school.id } };
      await send(api.POST("/schools/{school_id}/campuses", { params, body }));
    }
  }, options);
  const status = useAction(async (value: "active" | "inactive") => {
    if (!campus) return;
    const params = { path: { campus_id: campus.id } };
    await send(api.PATCH("/campuses/{campus_id}", { params, body: { status: value } }));
  }, options);
  return (
    <Dialog title={campus ? t("schools.editCampus") : t("schools.addCampusTo", { school: school.name })} onClose={onClose}>
      <Form error={save.error ?? status.error} onSubmit={(v) => void save.run(v)}>
        <TextField name="name" label={t("schools.campusName")} defaultValue={campus?.name} isRequired maxLength={200} autoFocus />
        <TextField name="location" label={t("schools.location")} defaultValue={campus?.location ?? ""} maxLength={300} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t(campus ? "schools.saveCampus" : "schools.addCampus")}
          </Button>
          {campus && (
            <Button
              isPending={status.pending}
              onPress={() => void status.run(campus.status === "active" ? "inactive" : "active")}
            >
              {t(campus.status === "active" ? "schools.closeCampus" : "schools.reopenCampus")}
            </Button>
          )}
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
