import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import { api, send, type Subject } from "../../api/client";
import { useAction } from "../../app/actions";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  ChangedNotice,
  Dialog,
  EmptyState,
  Form,
  LinkButton,
  Page,
  Status,
  TextField,
} from "../../components";
import { useSchools } from "../schools/useSchools";
import { ACADEMICS, listed, Loaded, useSeenVersion, useSubjects } from "./data";

export function SubjectsPage() {
  const { t } = useTranslation();
  const { id: schoolId = "" } = useParams();
  const { can } = usePermissions();
  const subjects = useSubjects(schoolId);
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<string | null>(null);
  const active = useSchools().data?.find((s) => s.id === schoolId)?.status === "active";
  const manages = active && can("academic.manage", schoolId);
  return (
    <Loaded query={subjects}>
      {(list) => {
        const chosen = list.find((s) => s.id === editing);
        return (
          <Page
            title={t("academics.subjects")}
            actions={<LinkButton to={`/academics?school=${schoolId}`}>{t("academics.back")}</LinkButton>}
          >
            {list.length ? (
              <ul className="plain">
                {list.map((subject) => (
                  <li key={subject.id}>
                    <span>
                      {subject.name} {subject.status === "inactive" && <Status value="inactive" />}
                      {subject.code && <span className="hint">{subject.code}</span>}
                    </span>
                    {manages && (
                      <Button
                        aria-label={t("academics.editNamed", { name: subject.name })}
                        onPress={() => setEditing(subject.id)}
                      >
                        {t("common.edit")}
                      </Button>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState>{t("academics.noSubjects")}</EmptyState>
            )}
            {manages && (
              <div>
                <Button kind="primary" onPress={() => setAdding(true)}>
                  {t("academics.addSubjects")}
                </Button>
              </div>
            )}
            {adding && <AddSubjects schoolId={schoolId} onClose={() => setAdding(false)} />}
            {chosen && <EditSubject key={chosen.id} subject={chosen} onClose={() => setEditing(null)} />}
          </Page>
        );
      }}
    </Loaded>
  );
}

function AddSubjects({ schoolId, onClose }: { schoolId: string; onClose: () => void }) {
  const { t } = useTranslation();
  const add = useAction(
    async (v: Record<string, string>) => {
      const body = { subjects: listed(v.names).map((name) => ({ name })) };
      await send(api.POST("/schools/{school_id}/subjects", { params: { path: { school_id: schoolId } }, body }));
    },
    { refresh: [ACADEMICS], success: t("academics.subjectsAdded"), onDone: onClose },
  );
  return (
    <Dialog title={t("academics.addSubjects")} onClose={onClose}>
      <Form error={add.error} onSubmit={(v) => void add.run(v)}>
        <TextField
          name="names"
          label={t("academics.subjectNames")}
          hint={t("academics.subjectNamesHint")}
          isRequired
          autoFocus
        />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={add.pending}>
            {t("academics.addSubjects")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function EditSubject({ subject, onClose }: { subject: Subject; onClose: () => void }) {
  const { t } = useTranslation();
  const params = { path: { subject_id: subject.id } };
  const options = { refresh: [ACADEMICS], success: t("academics.subjectSaved"), onDone: onClose };
  const save = useAction(
    async (body: Partial<Pick<Subject, "name" | "code" | "status">>, version: number) => {
      await send(api.PATCH("/subjects/{subject_id}", { params, body: { ...body, version } }));
    },
    options,
  );
  const remove = useAction(() => send(api.DELETE("/subjects/{subject_id}", { params })), {
    ...options,
    success: t("academics.subjectDeleted"),
  });
  const version = useSeenVersion(subject.version, save.error);
  const other = subject.status === "active" ? "inactive" : "active";
  return (
    <Dialog title={t("academics.editSubject")} onClose={onClose}>
      <ChangedNotice
        error={save.error}
        refresh={ACADEMICS}
        items={[
          [t("academics.subjectName"), subject.name],
          [t("academics.subjectCode"), subject.code ?? t("academics.notSet")],
          [t("users.status"), <Status value={subject.status} />],
        ]}
      />
      <Form
        error={save.error ?? remove.error}
        onSubmit={(v) => void save.run({ name: v.name, code: v.code || null }, version)}
      >
        <TextField name="name" label={t("academics.subjectName")} defaultValue={subject.name} isRequired maxLength={200} autoFocus />
        <TextField name="code" label={t("academics.subjectCode")} defaultValue={subject.code ?? ""} maxLength={20} />
        <p className="hint">{t("academics.inactiveHint")}</p>
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("academics.saveSubject")}
          </Button>
          <Button isPending={save.pending} onPress={() => void save.run({ status: other }, version)}>
            {t(other === "inactive" ? "academics.deactivate" : "academics.activate")}
          </Button>
          <Button kind="quiet" isPending={remove.pending} onPress={() => void remove.run()}>
            {t("academics.deleteSubject")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
