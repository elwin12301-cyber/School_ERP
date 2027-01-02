import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import { type AdmissionCheck, type AdmissionDocument, api, type Applicant, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, ConfirmDialog, Copyable, Details, Dialog, Form, LinkButton, Notice, Page, Section, SelectField, Status, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { ChildFields, childValues } from "../apply/ChildFields";
import { fileBody, useAge } from "../apply/data";
import { FileForm } from "../apply/FileForm";
import { useSchools } from "../schools/useSchools";
import { AdmitDialog } from "./AdmitDialog";
import { ADMISSIONS, DOCUMENTS, useAdmissionData } from "./data";
import { DecideDialog } from "./DecideDialog";

export function ApplicationPage() {
  const id = useParams().id ?? "";
  const query = useAdmissionData(["application", id], () =>
    send(api.GET("/admission-applications/{application_id}", { params: { path: { application_id: id } } })),
  );
  return <Loaded query={query}>{(now) => <One now={now} />}</Loaded>;
}

const OVER = ["admitted", "not_selected", "withdrawn"];
const OPEN_TO_DECISION = ["received", "waiting_list", "offered", "not_selected"];

function One({ now }: { now: Applicant }) {
  const { t } = useTranslation();
  const dates = useDates();
  const { can } = usePermissions();
  const schools = useSchools().data ?? [];
  const handles = schools.some((s) => can("admission.handle", s.id) || s.campuses.some((c) => can("admission.handle", s.id, c.id)));
  const changes = handles && now.state !== "admitted";
  const decides = schools.some(
    (s) => s.id === now.school_id && (can("admission.decide", s.id) || s.campuses.some((c) => can("admission.decide", s.id, c.id))),
  );
  const admits = schools.some(
    (s) => s.id === now.school_id && (can("admission.admit", s.id) || s.campuses.some((c) => can("admission.admit", s.id, c.id))),
  );
  const ongoing = !OVER.includes(now.state);
  const [dialog, setDialog] = useState<"edit" | "withdraw" | "code" | "request" | "decide" | "admit" | null>(null);
  const [code, setCode] = useState("");
  const params = { path: { application_id: now.id } };
  const close = () => setDialog(null);
  const refresh = [ADMISSIONS];
  const update = useAction(
    (body: { checked?: boolean; withdraw?: boolean; reason?: string }) =>
      send(api.PATCH("/admission-applications/{application_id}", { params, body: { version: now.version, ...body } })),
    { refresh, success: t("admissions.saved"), onDone: close },
  );
  const newCode = useAction(() => send(api.POST("/admission-applications/{application_id}/code", { params })), {
    refresh,
    onDone: (answer) => setCode(answer.code),
  });
  const answer = useAction(
    (accept: boolean) => send(api.POST("/admission-applications/{application_id}/offer-answer", { params, body: { accept } })),
    { refresh, success: t("admissions.saved") },
  );
  return (
    <Page title={now.full_name} actions={<LinkButton to="/applications">{t("admissions.back")}</LinkButton>}>
      <p>
        {now.number} <Status value={now.state} />
      </p>
      {now.probable_duplicates.length > 0 && (
        <Notice>
          <p>{t("admissions.one.duplicate")}</p>
          {now.probable_duplicates.map((other, i) => (
            <LinkButton key={other} to={`/applications/${other}`}>
              {t("admissions.one.other", { number: i + 1 })}
            </LinkButton>
          ))}
        </Notice>
      )}
      {update.error && !dialog && <Notice kind="error">{update.error.message}</Notice>}
      <Details
        items={[
          [t("apply.class"), now.class_name],
          [t("apply.child.born_on"), dates.date(now.born_on)],
          [t("apply.child.gender"), t(`apply.genders.${now.gender}`)],
          ...(["previous_school", "previous_class", "address", "mother_tongue", "nationality", "social_category"] as const)
            .filter((f) => now[f])
            .map((f) => [t(`apply.child.${f}`), now[f]] as [string, string]),
          [t("admissions.list.source"), t(`admissions.sources.${now.source}`)],
        ]}
      />
      <Section title={t("admissions.one.family")}>
        <ul className="plain">
          {now.guardians.map((g, i) => (
            <li key={i}>
              <span>
                {g.name}
                <span className="hint">{[t(`apply.relationships.${g.relationship}`), g.phone, g.email, g.occupation].filter(Boolean).join(", ")}</span>
              </span>
              {g.is_main && <span className="hint">{t("status.mainContact")}</span>}
            </li>
          ))}
        </ul>
      </Section>
      {now.checks.length > 0 && <Checks now={now} changes={changes && ongoing} />}
      <Documents now={now} changes={changes && ongoing} />
      {now.decisions.length > 0 && <History now={now} />}
      {answer.error && <Notice kind="error">{answer.error.message}</Notice>}
      {decides && OPEN_TO_DECISION.includes(now.state) && (
        <div className="actions">
          <Button kind="primary" onPress={() => setDialog("decide")}>
            {t("admissions.decide.button")}
          </Button>
        </div>
      )}
      {changes && now.state === "offered" && (
        <div className="actions">
          <Button isPending={answer.pending} onPress={() => void answer.run(true)}>
            {t("admissions.decide.accepted")}
          </Button>
          <Button isPending={answer.pending} onPress={() => void answer.run(false)}>
            {t("admissions.decide.declined")}
          </Button>
        </div>
      )}
      {now.student_id && (
        <div className="actions">
          <LinkButton to={`/students/${now.student_id}`}>{t("admissions.admit.open")}</LinkButton>
        </div>
      )}
      {now.state === "accepted" && admits && (
        <div className="actions">
          <Button kind="primary" onPress={() => setDialog("admit")}>
            {t("admissions.admit.button")}
          </Button>
        </div>
      )}
      {dialog === "admit" && <AdmitDialog now={now} onClose={close} />}
      {dialog === "decide" && <DecideDialog schoolId={now.school_id} ids={[now.id]} onClose={close} />}
      {changes && (
        <div className="actions">
          {ongoing && (
            <Button isPending={update.pending} onPress={() => void update.run({ checked: !now.checked })}>
              {t(now.checked ? "admissions.one.uncheck" : "admissions.one.markChecked")}
            </Button>
          )}
          <Button onPress={() => setDialog("edit")}>{t("admissions.one.edit")}</Button>
          {ongoing && <Button onPress={() => setDialog("request")}>{t("admissions.one.ask")}</Button>}
          <Button
            onPress={() => {
              setCode("");
              setDialog("code");
            }}
          >
            {t("admissions.one.newCode")}
          </Button>
          {ongoing && (
            <Button kind="quiet" onPress={() => setDialog("withdraw")}>
              {t("apply.mine.withdraw")}
            </Button>
          )}
        </div>
      )}
      {dialog === "edit" && <Edit now={now} onClose={close} />}
      {dialog === "request" && <Request now={now} onClose={close} />}
      {dialog === "withdraw" && (
        <ConfirmDialog
          title={t("apply.mine.withdraw")}
          action={t("apply.mine.withdraw")}
          danger
          askReason
          pending={update.pending}
          error={update.error}
          onConfirm={(reason) => void update.run({ withdraw: true, reason })}
          onClose={close}
        >
          <p>{t("apply.mine.withdrawHint")}</p>
        </ConfirmDialog>
      )}
      {dialog === "code" && (
        <Dialog title={t("admissions.one.newCode")} onClose={close}>
          {newCode.error && <Notice kind="error">{newCode.error.message}</Notice>}
          {code ? (
            <>
              <p>{t("admissions.one.codeOnce", { number: now.number })}</p>
              <Copyable value={code} label={t("apply.code")} />
            </>
          ) : (
            <p>{t("admissions.one.codeHint")}</p>
          )}
          <div className="actions">
            {!code && (
              <Button kind="primary" isPending={newCode.pending} onPress={() => void newCode.run()}>
                {t("admissions.one.newCode")}
              </Button>
            )}
            <Button onPress={close}>{t("common.close")}</Button>
          </div>
        </Dialog>
      )}
    </Page>
  );
}

function History({ now }: { now: Applicant }) {
  const { t } = useTranslation();
  const dates = useDates();
  return (
    <Section title={t("admissions.decide.history")}>
      <ul className="plain">
        {now.decisions.map((d, i) => (
          <li key={i}>
            <span>
              {t(`admissions.decide.kinds.${d.kind}`)}
              {d.last_day && d.kind === "offer" && `, ${t("admissions.decide.until", { date: dates.date(d.last_day) })}`}
              <span className="hint">
                {[d.by ?? t("admissions.decide.byFamily"), dates.date(d.at.slice(0, 10)), d.reason].filter(Boolean).join(", ")}
              </span>
            </span>
          </li>
        ))}
      </ul>
    </Section>
  );
}

function Checks({ now, changes }: { now: Applicant; changes: boolean }) {
  const { t } = useTranslation();
  const age = useAge();
  const [accepting, setAccepting] = useState<AdmissionCheck | null>(null);
  const override = useAction(
    (check: AdmissionCheck["check"], reason: string) =>
      send(api.POST("/admission-applications/{application_id}/overrides", { params: { path: { application_id: now.id } }, body: { check, reason } })),
    { refresh: [ADMISSIONS], success: t("admissions.saved"), onDone: () => setAccepting(null) },
  );
  const documents = (list: string) =>
    list
      .split(",")
      .filter(Boolean)
      .map((d) => t(`admissions.documents.${d as AdmissionDocument}`))
      .join(", ") || t("admissions.one.nothing");
  const shown = (check: AdmissionCheck) => {
    if (check.check === "age") {
      const [low, high] = check.wanted.split("-");
      const wanted = [low ? t("apply.ask.minAge", { age: age(Number(low)) }) : null, high ? t("apply.ask.maxAge", { age: age(Number(high)) }) : null];
      return t("admissions.one.wantedFound", { wanted: wanted.filter(Boolean).join(", "), found: age(Number(check.found)) });
    }
    if (check.check === "documents") return t("admissions.one.wantedFound", { wanted: documents(check.wanted), found: documents(check.found) });
    return t("admissions.one.wantedFound", { wanted: check.wanted, found: check.found || t("admissions.one.nothing") });
  };
  return (
    <Section title={t("admissions.one.checks")}>
      <p className="hint">{t("admissions.one.checksHint")}</p>
      <ul className="plain">
        {now.checks.map((c) => (
          <li key={c.check}>
            <span>
              {t(`admissions.checks.${c.check}`)}: {t(`admissions.outcomes.${c.outcome}`)}
              <span className="hint">{shown(c)}</span>
              {c.override_reason && <span className="hint">{t("admissions.one.accepted", { reason: c.override_reason })}</span>}
            </span>
            {changes && c.outcome !== "met" && !c.override_reason && (
              <Button aria-label={t("admissions.one.acceptNamed", { name: t(`admissions.checks.${c.check}`) })} onPress={() => setAccepting(c)}>
                {t("admissions.one.accept")}
              </Button>
            )}
          </li>
        ))}
      </ul>
      {accepting && (
        <ConfirmDialog
          title={t("admissions.one.acceptNamed", { name: t(`admissions.checks.${accepting.check}`) })}
          action={t("admissions.one.accept")}
          askReason
          pending={override.pending}
          error={override.error}
          onConfirm={(reason) => void override.run(accepting.check, reason)}
          onClose={() => setAccepting(null)}
        >
          <p>{t("admissions.one.acceptHint")}</p>
        </ConfirmDialog>
      )}
    </Section>
  );
}

function Documents({ now, changes }: { now: Applicant; changes: boolean }) {
  const { t } = useTranslation();
  const add = useAction(
    (kind: AdmissionDocument, file: File) => {
      const params = { path: { application_id: now.id } };
      return send(api.POST("/admission-applications/{application_id}/documents", { params, ...fileBody(kind, file) }));
    },
    { refresh: [ADMISSIONS], success: t("apply.files.added") },
  );
  const check = useAction(
    (document_id: string) => send(api.POST("/applicant-documents/{document_id}/checked", { params: { path: { document_id } } })),
    { refresh: [ADMISSIONS], success: t("admissions.saved") },
  );
  const waiting = now.requests.filter((r) => !r.done);
  return (
    <Section title={t("apply.files.title")}>
      {waiting.length > 0 && (
        <p className="hint">{t("admissions.one.asked", { list: waiting.map((r) => t(`admissions.documents.${r.kind}`)).join(", ") })}</p>
      )}
      {check.error && <Notice kind="error">{check.error.message}</Notice>}
      {!now.documents.length && <p>{t("admissions.one.noFiles")}</p>}
      <ul className="plain">
        {now.documents.map((d) => (
          <li key={d.id}>
            <span>
              {t(`admissions.documents.${d.kind}`)}
              <span className="hint">{t(d.checked ? "apply.files.checked" : "apply.files.received")}</span>
            </span>
            <span className="actions">
              <a className="button secondary" href={`/api/v1/applicant-documents/${d.id}`} download aria-label={t("admissions.one.openNamed", { name: t(`admissions.documents.${d.kind}`) })}>
                {t("admissions.one.open")}
              </a>
              {changes && !d.checked && (
                <Button aria-label={t("admissions.one.checkedNamed", { name: t(`admissions.documents.${d.kind}`) })} onPress={() => void check.run(d.id)}>
                  {t("admissions.one.checked")}
                </Button>
              )}
            </span>
          </li>
        ))}
      </ul>
      {changes && <FileForm key={now.documents.length} pending={add.pending} error={add.error} onAdd={(k, f) => void add.run(k, f)} />}
    </Section>
  );
}

function Edit({ now, onClose }: { now: Applicant; onClose: () => void }) {
  const { t } = useTranslation();
  const save = useAction(
    (v: Record<string, string>) => {
      const params = { path: { application_id: now.id } };
      const body = { version: now.version, ...childValues(v) };
      return send(api.PATCH("/admission-applications/{application_id}", { params, body }));
    },
    { refresh: [ADMISSIONS], success: t("admissions.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t("admissions.one.edit")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <ChildFields now={now} socialCategory={Boolean(now.social_category)} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("admissions.save")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function Request({ now, onClose }: { now: Applicant; onClose: () => void }) {
  const { t } = useTranslation();
  const save = useAction(
    (v: Record<string, string>) => {
      const params = { path: { application_id: now.id } };
      const body = { kind: v.kind as AdmissionDocument, note: v.note?.trim() || null };
      return send(api.POST("/admission-applications/{application_id}/document-requests", { params, body }));
    },
    { refresh: [ADMISSIONS], success: t("admissions.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t("admissions.one.ask")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <SelectField name="kind" label={t("apply.files.kind")} options={DOCUMENTS.map((d) => ({ value: d, label: t(`admissions.documents.${d}`) }))} />
        <TextField name="note" label={t("admissions.one.note")} hint={t("admissions.one.noteHint")} maxLength={500} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("admissions.save")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
