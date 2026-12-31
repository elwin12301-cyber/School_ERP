import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type ConsentPurpose, type House, send, type StudentSettings as Settings } from "../../api/client";
import { useAction } from "../../app/actions";
import {
  Button,
  CheckField,
  Dialog,
  EmptyState,
  FieldGroup,
  Form,
  LinkButton,
  Loading,
  Page,
  Section,
  Status,
  TextField,
} from "../../components";
import { Loaded, useSeenVersion } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, STUDENTS, useHouses, useRecords, useStudentSchools, useStudentSettings } from "./data";

const REPORTING = ["pen", "apaar_id", "social_category"] as const;

export function StudentSettings() {
  const { t } = useTranslation();
  const found = useStudentSchools("student.settings");
  const settings = useStudentSettings(found.school?.id);
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page title={t("students.settings.title")} actions={<LinkButton to="/students">{t("students.back")}</LinkButton>}>
      <SchoolChoice found={found} />
      <Loaded query={settings}>{(now) => <General key={now.school_id} now={now} />}</Loaded>
      <Purposes schoolId={found.school.id} />
      <Houses schoolId={found.school.id} />
    </Page>
  );
}

function General({ now }: { now: Settings }) {
  const { t } = useTranslation();
  const save = useAction(
    (v: Record<string, string>, version: number) =>
      send(
        api.PATCH("/schools/{school_id}/student-settings", {
          params: { path: { school_id: now.school_id } },
          body: {
            version,
            number_prefix: v.number_prefix ?? "",
            number_digits: Number(v.number_digits),
            next_number: Number(v.next_number),
            ...Object.fromEntries(REPORTING.map((name) => [name, v[name] === "on"])),
          },
        }),
      ),
    { refresh: [STUDENTS], success: t("students.settings.saved") },
  );
  const version = useSeenVersion(now.version, save.error);
  return (
    <Form error={save.error} onSubmit={(v) => void save.run(v, save.error?.code === "changed" ? version : now.version)}>
      <h2>{t("students.settings.numbers")}</h2>
      <TextField name="number_prefix" label={t("students.settings.prefix")} hint={t("students.settings.prefixHint")} defaultValue={now.number_prefix} maxLength={20} />
      <TextField name="number_digits" label={t("students.settings.digits")} inputMode="numeric" pattern="[1-8]" defaultValue={String(now.number_digits)} isRequired />
      <TextField
        key={now.next_number}
        name="next_number"
        label={t("students.settings.next")}
        inputMode="numeric"
        pattern="[0-9]*"
        maxLength={8}
        defaultValue={String(now.next_number)}
        isRequired
      />
      <FieldGroup legend={t("students.settings.reporting")} errorName="pen" columns={false}>
        <p className="hint">{t("students.settings.reportingHint")}</p>
        {REPORTING.map((name) => (
          <CheckField key={name} name={name} label={t(`students.restricted.${name}`)} defaultSelected={now[name]} />
        ))}
      </FieldGroup>
      <div className="actions">
        <Button type="submit" kind="primary" isPending={save.pending}>
          {t("students.settings.save")}
        </Button>
      </div>
    </Form>
  );
}

function Purposes({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState<ConsentPurpose | "new" | null>(null);
  const path = { school_id: schoolId };
  const query = useRecords(["purposes", schoolId], () =>
    send(api.GET("/schools/{school_id}/consent-purposes", { params: { path } })),
  );
  const options = { refresh: [STUDENTS], success: t("students.settings.saved"), onDone: () => setEditing(null) };
  const now = typeof editing === "object" ? editing : null;
  const save = useAction(async (v: Record<string, string>, status?: "active" | "inactive") => {
    const body = { name: v.name ?? "", description: v.description ?? "" };
    if (now) {
      const params = { path: { purpose_id: now.id } };
      const change = status ? { status } : body;
      await send(api.PATCH("/consent-purposes/{purpose_id}", { params, body: { version: now.version, ...change } as never }));
    } else await send(api.POST("/schools/{school_id}/consent-purposes", { params: { path }, body }));
  }, options);
  const other = now?.status === "active" ? "inactive" : "active";
  return (
    <Section title={t("students.settings.purposes")}>
      <p>{t("students.settings.purposesText")}</p>
      <Loaded query={query}>
        {(rows) => (
          <ul className="plain">
            {rows.map((row) => (
              <li key={row.id}>
                <span>
                  {row.name} {row.status === "inactive" && <Status value="inactive" />}
                  <span className="hint">{row.description}</span>
                </span>
                <Button aria-label={t("academics.editNamed", { name: row.name })} onPress={() => setEditing(row)}>
                  {t("common.edit")}
                </Button>
              </li>
            ))}
          </ul>
        )}
      </Loaded>
      <div>
        <Button onPress={() => setEditing("new")}>{t("students.settings.addPurpose")}</Button>
      </div>
      {editing && (
        <Dialog title={t(now ? "students.settings.editPurpose" : "students.settings.addPurpose")} onClose={() => setEditing(null)}>
          <Form error={save.error} onSubmit={(v) => void save.run(v)}>
            <TextField name="name" label={t("students.settings.purposeName")} defaultValue={now?.name} isRequired maxLength={200} autoFocus />
            <TextField name="description" label={t("students.settings.purposeText")} defaultValue={now?.description} isRequired maxLength={1000} />
            <div className="actions">
              <Button type="submit" kind="primary" isPending={save.pending}>
                {t("students.settings.savePurpose")}
              </Button>
              {now && (
                <Button isPending={save.pending} onPress={() => void save.run({}, other)}>
                  {t(other === "inactive" ? "academics.deactivate" : "academics.activate")}
                </Button>
              )}
              <Button onPress={() => setEditing(null)}>{t("common.cancel")}</Button>
            </div>
          </Form>
        </Dialog>
      )}
    </Section>
  );
}

function Houses({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState<House | "new" | null>(null);
  const query = useHouses(schoolId);
  const options = { refresh: [STUDENTS], success: t("students.settings.saved"), onDone: () => setEditing(null) };
  const now = typeof editing === "object" ? editing : null;
  const params = { path: { house_id: now?.id ?? "" } };
  const save = useAction(async (name: string, status?: "active" | "inactive") => {
    if (now) {
      const change = status ? { status } : { name };
      await send(api.PATCH("/houses/{house_id}", { params, body: { version: now.version, ...change } as never }));
    } else await send(api.POST("/schools/{school_id}/houses", { params: { path: { school_id: schoolId } }, body: { name } }));
  }, options);
  const remove = useAction(() => send(api.DELETE("/houses/{house_id}", { params })), options);
  const other = now?.status === "active" ? "inactive" : "active";
  return (
    <Section title={t("students.houses.title")}>
      <Loaded query={query}>
        {(rows) =>
          rows.length ? (
            <ul className="plain">
              {rows.map((row) => (
                <li key={row.id}>
                  <span>
                    {row.name} {row.status === "inactive" && <Status value="inactive" />}
                    <span className="hint">{t("students.houses.count", { count: row.students ?? 0 })}</span>
                  </span>
                  <Button aria-label={t("academics.editNamed", { name: row.name })} onPress={() => setEditing(row)}>
                    {t("common.edit")}
                  </Button>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState>{t("students.houses.none")}</EmptyState>
          )
        }
      </Loaded>
      <div>
        <Button onPress={() => setEditing("new")}>{t("students.houses.add")}</Button>
      </div>
      {editing && (
        <Dialog title={t(now ? "students.houses.edit" : "students.houses.add")} onClose={() => setEditing(null)}>
          <Form error={save.error ?? remove.error} onSubmit={(v) => void save.run(v.name ?? "")}>
            <TextField name="name" label={t("students.houses.name")} defaultValue={now?.name} isRequired maxLength={100} autoFocus />
            <div className="actions">
              <Button type="submit" kind="primary" isPending={save.pending}>
                {t("students.houses.save")}
              </Button>
              {now && (
                <>
                  <Button isPending={save.pending} onPress={() => void save.run("", other)}>
                    {t(other === "inactive" ? "academics.deactivate" : "academics.activate")}
                  </Button>
                  <Button kind="quiet" isPending={remove.pending} onPress={() => void remove.run()}>
                    {t("students.houses.delete")}
                  </Button>
                </>
              )}
              <Button onPress={() => setEditing(null)}>{t("common.cancel")}</Button>
            </div>
          </Form>
        </Dialog>
      )}
    </Section>
  );
}
