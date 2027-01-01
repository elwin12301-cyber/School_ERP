import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, type LeaveRequest, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, Dialog, Form, LinkButton, Loading, Page, SelectField, Status, Table, TextField, usePages } from "../../components";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useSectionName, useStudentSchools } from "../students/data";
import { ATTENDANCE } from "./data";

const STATES = ["waiting", "accepted", "refused", "withdrawn"] as const;
type State = (typeof STATES)[number];

/** Leave that guardians asked for in the portal. Accepting records it like any other leave. */
export function LeaveRequestsPage() {
  const { t } = useTranslation();
  const dates = useDates();
  const name = useSectionName();
  const found = useStudentSchools("attendance.mark");
  const [campus, setCampus] = useState("");
  const [status, setStatus] = useState<State | "">("waiting");
  const [asking, setAsking] = useState<LeaveRequest | null>(null);
  const chosen = found.campuses.find((c) => c.id === campus) ?? found.campuses[0];
  const pages = usePages([ATTENDANCE, "requests", chosen?.id, status], (cursor) =>
    chosen
      ? send(
          api.GET("/campuses/{campus_id}/leave-requests", {
            params: { path: { campus_id: chosen.id }, query: { ...(status ? { status } : {}), cursor } },
          }),
        )
      : Promise.resolve({ items: [], next_cursor: null }),
  );
  if (found.query.isPending) return <Loading />;
  if (!chosen) return <NotFound />;
  const days = (r: LeaveRequest) => (r.first_day === r.last_day ? dates.date(r.first_day) : dates.range(r.first_day, r.last_day));
  return (
    <Page title={t("attendance.requests.title")} actions={<LinkButton to="/attendance">{t("attendance.back")}</LinkButton>}>
      <div className="filters">
        <SchoolChoice found={found} />
        {found.campuses.length > 1 && (
          <SelectField
            label={t("academics.campus")}
            value={chosen.id}
            onChange={(e) => setCampus(e.target.value)}
            options={found.campuses.map((c) => ({ value: c.id, label: c.name }))}
          />
        )}
        <SelectField
          label={t("users.status")}
          value={status}
          onChange={(e) => setStatus(e.target.value as State | "")}
          options={[...STATES.map((s) => ({ value: s, label: t(`status.${s}`) })), { value: "", label: t("common.any") }]}
        />
      </div>
      <Table
        label={t("attendance.requests.title")}
        pages={pages}
        rowKey={(r) => r.id}
        empty={t("attendance.requests.none")}
        columns={[
          {
            title: t("students.name"),
            cell: (r) => (
              <>
                <Link to={`/students/${r.student_id}`}>{r.full_name}</Link>
                {r.class_name && <span className="hint">{name(r)}</span>}
              </>
            ),
          },
          { title: t("attendance.requests.days"), cell: days },
          {
            title: t("common.reason"),
            cell: (r) => (
              <>
                {t(`attendance.kinds.${r.kind}`)}
                {r.note && <span className="hint">{r.note}</span>}
              </>
            ),
          },
          {
            title: t("attendance.askedBy"),
            cell: (r) => (
              <>
                {r.asked_by}
                <span className="hint">{dates.long(r.asked_at)}</span>
              </>
            ),
          },
          {
            title: t("users.status"),
            cell: (r) =>
              r.may_decide ? (
                <Button aria-label={t("attendance.requests.decideNamed", { name: r.full_name })} onPress={() => setAsking(r)}>
                  {t("attendance.requests.decide")}
                </Button>
              ) : (
                <>
                  <Status value={r.status} />
                  {r.decided_by && <span className="hint">{[r.decided_by, r.answer].filter(Boolean).join(": ")}</span>}
                </>
              ),
          },
        ]}
      />
      {asking && <Decide key={asking.id} row={asking} days={days(asking)} onClose={() => setAsking(null)} />}
    </Page>
  );
}

function Decide({ row, days, onClose }: { row: LeaveRequest; days: string; onClose: () => void }) {
  const { t } = useTranslation();
  const [answer, setAnswer] = useState("");
  const [reason, setReason] = useState("");
  const [old, setOld] = useState(false);
  const decide = useAction(
    (accept: boolean) =>
      send(
        api.POST("/leave-requests/{leave_request_id}/decision", {
          params: { path: { leave_request_id: row.id } },
          body: { version: row.version, accept, answer: answer.trim() || null, reason: reason.trim() || null },
        }),
      ),
    { refresh: [ATTENDANCE], success: t("attendance.requests.decided"), onDone: onClose },
  );
  // When the answer is not what is missing, the days are past the time limit and need a reason.
  if (decide.error?.code === "reason_required" && !decide.error.fields.answer && !old) setOld(true);
  return (
    <Dialog title={t("attendance.requests.decideNamed", { name: row.full_name })} onClose={onClose}>
      <Form error={decide.error} onSubmit={() => void decide.run(true)}>
        <p>{[days, t(`attendance.kinds.${row.kind}`), row.note].filter(Boolean).join(", ")}</p>
        <TextField name="answer" label={t("attendance.requests.answer")} hint={t("attendance.requests.answerHint")} value={answer} onChange={setAnswer} minLength={3} maxLength={500} />
        {old && (
          <TextField name="reason" label={t("common.reason")} hint={t("attendance.oldLeaveHint")} value={reason} onChange={setReason} isRequired minLength={3} maxLength={500} />
        )}
        <div className="actions">
          <Button type="submit" kind="primary" isPending={decide.pending}>
            {t("attendance.requests.accept")}
          </Button>
          <Button kind="danger" isPending={decide.pending} onPress={() => void decide.run(false)}>
            {t("attendance.requests.refuse")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
