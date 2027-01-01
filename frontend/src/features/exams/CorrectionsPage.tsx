import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type ResultCorrection, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { useMe } from "../../app/session";
import { Button, Details, Dialog, Form, LinkButton, Loading, Page, SelectField, Status, Table, TextField, usePages } from "../../components";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { EXAMS } from "./data";

const STATES = ["waiting", "approved", "refused", "withdrawn"] as const;

export function CorrectionsPage() {
  const { t } = useTranslation();
  const dates = useDates();
  const me = useMe();
  const found = useStudentSchools("result.view");
  const [status, setStatus] = useState<(typeof STATES)[number]>("waiting");
  const [deciding, setDeciding] = useState<ResultCorrection | null>(null);
  const school_id = found.school?.id ?? "";
  const text = useValue();
  const pages = usePages([EXAMS, "corrections", school_id, status, "pages"], (cursor) =>
    send(api.GET("/schools/{school_id}/result-corrections", { params: { path: { school_id }, query: { status, cursor } } })),
  );
  const withdraw = useAction(
    (correction_id: string) => send(api.POST("/result-corrections/{correction_id}/withdraw", { params: { path: { correction_id } } })),
    { refresh: [EXAMS], success: t("exams.corrections.withdrawn") },
  );
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page title={t("exams.corrections.title")} actions={<LinkButton to="/exams">{t("exams.back")}</LinkButton>}>
      <div className="filters">
        <SchoolChoice found={found} />
        <SelectField
          label={t("users.status")}
          value={status}
          onChange={(e) => setStatus(e.target.value as "waiting")}
          options={STATES.map((s) => ({ value: s, label: t(`status.${s}`) }))}
        />
      </div>
      <Table
        label={t("exams.corrections.title")}
        pages={pages}
        rowKey={(r) => r.id}
        empty={t("exams.corrections.none")}
        columns={[
          {
            title: t("students.name"),
            cell: (r) => (
              <>
                {r.full_name}
                <span className="hint">{r.class_name}</span>
              </>
            ),
          },
          {
            title: t("exams.corrections.what"),
            cell: (r) => (
              <>
                {[r.subject, r.what].filter(Boolean).join(", ")}
                <span className="hint">{t("exams.corrections.change", { old: text(r.old), new: text(r.new) })}</span>
                <span className="hint">{r.reason}</span>
              </>
            ),
          },
          {
            title: t("fees.requests.asked"),
            cell: (r) => (
              <>
                {r.asked_by}
                <span className="hint">{dates.long(r.asked_at)}</span>
              </>
            ),
          },
          {
            title: t("fees.requests.decision"),
            cell: (r) =>
              r.may_decide ? (
                <Button kind="primary" aria-label={t("fees.requests.decideNamed", { name: r.full_name })} onPress={() => setDeciding(r)}>
                  {t("fees.requests.decide")}
                </Button>
              ) : r.status === "waiting" ? (
                <>
                  <Status value="waiting" />
                  {r.asked_by === me.full_name && (
                    <Button
                      kind="quiet"
                      aria-label={t("fees.requests.withdrawNamed", { name: r.full_name })}
                      onPress={() => void withdraw.run(r.id)}
                    >
                      {t("fees.requests.withdraw")}
                    </Button>
                  )}
                </>
              ) : (
                <>
                  <Status value={r.status} />
                  <span className="hint">{[r.decided_by, r.note].filter(Boolean).join(", ")}</span>
                </>
              ),
          },
        ]}
      />
      {deciding && <Decide request={deciding} onClose={() => setDeciding(null)} />}
    </Page>
  );
}

/** "absent" and "exempt" come as words of the API. */
function useValue() {
  const { t } = useTranslation();
  return (value: string | null) => (value === null ? t("audit.empty") : value === "absent" || value === "exempt" ? t(`exams.states.${value}`) : value);
}

function Decide({ request, onClose }: { request: ResultCorrection; onClose: () => void }) {
  const { t } = useTranslation();
  const text = useValue();
  const [note, setNote] = useState("");
  const save = useAction(
    (approve: boolean) =>
      send(
        api.POST("/result-corrections/{correction_id}/decision", {
          params: { path: { correction_id: request.id } },
          body: { version: request.version, approve, note: note.trim() || null },
        }),
      ),
    { refresh: [EXAMS], success: t("exams.corrections.decided"), onDone: onClose },
  );
  return (
    <Dialog title={t("fees.requests.decideNamed", { name: request.full_name })} onClose={onClose}>
      <Form error={save.error} onSubmit={() => void save.run(true)}>
        <Details
          items={[
            [t("exams.corrections.what"), [request.subject, request.what].filter(Boolean).join(", ")],
            [t("exams.corrections.old"), text(request.old)],
            [t("exams.corrections.new"), <strong>{text(request.new)}</strong>],
          ]}
        />
        <p>{t("fees.requests.because", { name: request.asked_by, reason: request.reason })}</p>
        <p>{t("exams.corrections.again", { count: request.cards })}</p>
        <TextField name="note" label={t("students.note")} hint={t("fees.requests.noteHint")} value={note} onChange={setNote} minLength={3} maxLength={500} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("fees.requests.approve")}
          </Button>
          <Button kind="danger" isPending={save.pending} onPress={() => void save.run(false)}>
            {t("fees.requests.refuse")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
