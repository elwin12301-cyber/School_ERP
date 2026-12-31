import { useState } from "react";
import { useTranslation } from "react-i18next";

import {
  type AcademicYear,
  api,
  type ClassSubjectInput,
  type ClassSubjectsResult,
  send,
  type YearClass,
} from "../../api/client";
import { useAction } from "../../app/actions";
import {
  Button,
  ChangedNotice,
  CheckField,
  Details,
  Dialog,
  EmptyState,
  FieldGroup,
  Form,
  LinkButton,
  Notice,
  Section,
  SelectField,
} from "../../components";
import { ACADEMICS, Loaded, useClassName, useSeenVersion, useSubjects, useYearClasses } from "./data";

type Props = { year: AcademicYear; item: YearClass; manages: boolean };
type Requirement = ClassSubjectInput["requirement"];

export function ClassSubjects({ year, item, manages }: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState<"choose" | "copy" | null>(null);
  const close = () => setOpen(null);
  return (
    <Section title={t("academics.subjects")}>
      {item.subjects.length ? (
        <ul className="plain">
          {item.subjects.map((s) => (
            <li key={s.id}>
              <span>
                {s.name}
                {s.code && <span className="hint">{s.code}</span>}
              </span>
              <span>{t(`academics.${s.requirement}`)}</span>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState>{t("academics.noClassSubjects")}</EmptyState>
      )}
      {manages && (
        <div className="actions">
          <Button onPress={() => setOpen("choose")}>{t("academics.chooseSubjects")}</Button>
          {item.subjects.length > 0 && (
            <Button onPress={() => setOpen("copy")}>{t("academics.copySubjects")}</Button>
          )}
        </div>
      )}
      {open === "choose" && <ChooseSubjects year={year} item={item} onClose={close} />}
      {open === "copy" && <CopySubjects year={year} item={item} onClose={close} />}
    </Section>
  );
}

function ChooseSubjects({ year, item, onClose }: Omit<Props, "manages"> & { onClose: () => void }) {
  const { t } = useTranslation();
  const subjects = useSubjects(year.school_id);
  const [chosen, setChosen] = useState<Record<string, string>>(() =>
    Object.fromEntries(item.subjects.map((s) => [s.subject_id, s.requirement])),
  );
  const [preview, setPreview] = useState<ClassSubjectsResult | null>(null);
  const save = useAction(
    async (version: number, confirmed: boolean) => {
      const request = (asPreview: boolean) =>
        send(
          api.PUT("/academic-years/{year_id}/classes/{class_id}/subjects", {
            params: { path: { year_id: year.id, class_id: item.class_id } },
            body: {
              version,
              preview: asPreview,
              subjects: Object.entries(chosen)
                .filter(([, value]) => value)
                .map(([subject_id, value]) => ({ subject_id, requirement: value as Requirement })),
            },
          }),
        );
      const result = await request(!confirmed);
      // Adding needs no confirmation. Removing does, because teachers and combinations may change.
      if (confirmed || result.changes.some((c) => c.removed.length)) return result;
      return request(false);
    },
    {
      refresh: [ACADEMICS],
      onDone: (result) => (result.saved ? onClose() : setPreview(result)),
    },
  );
  const version = useSeenVersion(item.version, save.error);
  return (
    <Dialog title={t("academics.chooseSubjectsFor", { name: item.name })} onClose={onClose}>
      <ChangedNotice
        error={save.error}
        refresh={ACADEMICS}
        items={item.subjects.map((s) => [s.name, t(`academics.${s.requirement}`)])}
      />
      {preview ? (
        <Confirm
          preview={preview}
          action={t("academics.saveSubjects")}
          pending={save.pending}
          error={save.error}
          onConfirm={() => void save.run(version, true)}
          onBack={() => {
            save.clear();
            setPreview(null);
          }}
        />
      ) : (
        <Loaded query={subjects}>
          {(list) => {
            const offered = list.filter(
              (s) => s.status === "active" || item.subjects.some((x) => x.subject_id === s.id),
            );
            if (!offered.length) {
              return (
                <EmptyState
                  action={
                    <LinkButton to={`/academics/schools/${year.school_id}/subjects`}>
                      {t("academics.manageSubjects")}
                    </LinkButton>
                  }
                >
                  {t("academics.noSubjects")}
                </EmptyState>
              );
            }
            return (
              <Form error={save.error} onSubmit={() => void save.run(version, false)}>
                {offered.map((s) => (
                  <SelectField
                    key={s.id}
                    label={s.name}
                    value={chosen[s.id] ?? ""}
                    onChange={(e) => setChosen({ ...chosen, [s.id]: e.target.value })}
                    options={["", "compulsory", "optional"].map((value) => ({
                      value,
                      label: t(`academics.${value || "notTaught"}`),
                    }))}
                  />
                ))}
                <div className="actions">
                  <Button type="submit" kind="primary" isPending={save.pending}>
                    {t("academics.saveSubjects")}
                  </Button>
                  <Button onPress={onClose}>{t("common.cancel")}</Button>
                </div>
              </Form>
            );
          }}
        </Loaded>
      )}
    </Dialog>
  );
}

function CopySubjects({ year, item, onClose }: Omit<Props, "manages"> & { onClose: () => void }) {
  const { t } = useTranslation();
  const classes = useYearClasses(year.id);
  const nameOf = useClassName(classes.data ?? []);
  const [targets, setTargets] = useState<string[]>([]);
  const [preview, setPreview] = useState<ClassSubjectsResult | null>(null);
  const copy = useAction(
    (class_ids: string[], asPreview: boolean) =>
      send(
        api.POST("/academic-years/{year_id}/classes/{class_id}/subjects/copy", {
          params: { path: { year_id: year.id, class_id: item.class_id } },
          body: { class_ids, preview: asPreview },
        }),
      ),
    {
      refresh: [ACADEMICS],
      onDone: (result) => (result.saved ? onClose() : setPreview(result)),
    },
  );
  return (
    <Dialog title={t("academics.copySubjectsFrom", { name: item.name })} onClose={onClose}>
      {preview ? (
        <Confirm
          preview={preview}
          action={t("academics.copySubjects")}
          pending={copy.pending}
          error={copy.error}
          onConfirm={() => void copy.run(targets, false)}
          onBack={() => {
            copy.clear();
            setPreview(null);
          }}
        />
      ) : (
        <Form
          error={copy.error}
          onSubmit={(v) => {
            const picked = (classes.data ?? []).map((c) => c.class_id).filter((id) => `pick.${id}` in v);
            setTargets(picked);
            void copy.run(picked, true);
          }}
        >
          <p>{t("academics.copySubjectsText")}</p>
          <FieldGroup legend={t("academics.copyTo")} errorName="class_ids">
            {(classes.data ?? [])
              .filter((c) => c.class_id !== item.class_id)
              .map((c) => (
                <CheckField
                  key={c.class_id}
                  name={`pick.${c.class_id}`}
                  value="yes"
                  label={nameOf(c)}
                  defaultSelected={targets.includes(c.class_id)}
                />
              ))}
          </FieldGroup>
          <div className="actions">
            <Button type="submit" kind="primary" isPending={copy.pending}>
              {t("academics.checkChanges")}
            </Button>
            <Button onPress={onClose}>{t("common.cancel")}</Button>
          </div>
        </Form>
      )}
    </Dialog>
  );
}

type ConfirmProps = {
  preview: ClassSubjectsResult;
  action: string;
  pending: boolean;
  error: Parameters<typeof Form>[0]["error"];
  onConfirm: () => void;
  onBack: () => void;
};

/** What will change, exactly as the server worked it out. */
function Confirm({ preview, action, pending, error, onConfirm, onBack }: ConfirmProps) {
  const { t } = useTranslation();
  return (
    <Form error={error} onSubmit={onConfirm}>
      {preview.changes.map((change) => {
        const lines = (["added", "removed", "changed"] as const).filter((k) => change[k].length);
        return (
          <div key={change.class_id} className="rows">
            <h3>{change.class_name}</h3>
            {lines.length ? (
              <Details items={lines.map((k) => [t(`academics.subjectsChange.${k}`), change[k].join(", ")])} />
            ) : (
              <p>{t("academics.subjectsChange.none")}</p>
            )}
            {change.affected_students > 0 && (
              <Notice kind="error">{t("academics.affectedStudents", { count: change.affected_students })}</Notice>
            )}
            {change.affected_teachers.length > 0 && (
              <Notice>
                <p>{t("academics.affectedTeachers")}</p>
                <ul>
                  {change.affected_teachers.map((a, i) => (
                    <li key={i}>
                      {t("academics.affectedTeacher", {
                        name: a.full_name,
                        subject: a.subject_name,
                        section: a.section_name ?? t("academics.unnamed"),
                      })}
                    </li>
                  ))}
                </ul>
              </Notice>
            )}
          </div>
        );
      })}
      <div className="actions">
        <Button type="submit" kind="primary" isPending={pending} autoFocus>
          {action}
        </Button>
        <Button onPress={onBack}>{t("common.back")}</Button>
      </div>
    </Form>
  );
}
