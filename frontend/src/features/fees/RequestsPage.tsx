import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, type FeeRequest, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { useMe } from "../../app/session";
import { Button, Dialog, Form, LinkButton, Loading, Page, SelectField, Status, Table, TextField, usePages } from "../../components";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { FEES, useMoney } from "./data";

const STATES = ["waiting", "approved", "refused", "withdrawn"] as const;

export function RequestsPage() {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const me = useMe();
  const found = useStudentSchools("fee.view");
  const [status, setStatus] = useState<(typeof STATES)[number]>("waiting");
  const [deciding, setDeciding] = useState<FeeRequest | null>(null);
  const school_id = found.school?.id ?? "";
  const pages = usePages([FEES, "requests", school_id, status], (cursor) =>
    send(api.GET("/schools/{school_id}/fee-requests", { params: { path: { school_id }, query: { status, cursor } } })),
  );
  const withdraw = useAction(
    (fee_request_id: string) => send(api.POST("/fee-requests/{fee_request_id}/withdraw", { params: { path: { fee_request_id } } })),
    { refresh: [FEES], success: t("fees.requests.withdrawn") },
  );
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page title={t("fees.requests.title")} actions={<LinkButton to="/fees">{t("fees.back")}</LinkButton>}>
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
        label={t("fees.requests.title")}
        pages={pages}
        rowKey={(r) => r.id}
        empty={t("fees.requests.none")}
        columns={[
          {
            title: t("students.name"),
            cell: (r) => (
              <>
                <Link to={`/fees/students/${r.student_id}`}>{r.full_name}</Link>
                <span className="hint">{r.class_name}</span>
              </>
            ),
          },
          {
            title: t("fees.requests.what"),
            cell: (r) => (
              <>
                {r.summary}
                <span className="hint">{r.reason}</span>
              </>
            ),
          },
          { title: t("fees.amount"), cell: (r) => money(r.amount) },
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
                  <span className="hint">{[r.decided_by, r.decision_note].filter(Boolean).join(", ")}</span>
                </>
              ),
          },
        ]}
      />
      {deciding && <Decide request={deciding} onClose={() => setDeciding(null)} />}
    </Page>
  );
}

function Decide({ request, onClose }: { request: FeeRequest; onClose: () => void }) {
  const { t } = useTranslation();
  const money = useMoney();
  const [note, setNote] = useState("");
  const save = useAction(
    (approve: boolean) =>
      send(
        api.POST("/fee-requests/{fee_request_id}/decision", {
          params: { path: { fee_request_id: request.id } },
          body: { version: request.version, approve, note: note.trim() || null },
        }),
      ),
    { refresh: [FEES], success: t("fees.requests.decided"), onDone: onClose },
  );
  return (
    <Dialog title={t("fees.requests.decideNamed", { name: request.full_name })} onClose={onClose}>
      <Form error={save.error} onSubmit={() => void save.run(true)}>
        <p>
          <strong>{request.summary}</strong>, {money(request.amount)}
        </p>
        <p>{t("fees.requests.because", { name: request.asked_by, reason: request.reason })}</p>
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
