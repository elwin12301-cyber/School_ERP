import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams, useSearchParams } from "react-router";

import { type ApplicationLine, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, CheckField, ConfirmDialog, EmptyState, LinkButton, Loading, Notice, Page, Section, Status, Table, usePages } from "../../components";
import { Loaded } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { ADMISSIONS, useAdmissionData, useRounds } from "./data";
import { DecideDialog } from "./DecideDialog";
import { Steps } from "./Steps";

/** Seats of each class, and where they went. */
export function Places() {
  const { t } = useTranslation();
  const found = useStudentSchools("admission.view");
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page title={t("admissions.places.title")} actions={<LinkButton to={`/applications?school=${found.school.id}`}>{t("admissions.back")}</LinkButton>}>
      <SchoolChoice found={found} />
      <Rounds key={found.school.id} schoolId={found.school.id} />
    </Page>
  );
}

function Rounds({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const rounds = useRounds(schoolId);
  return (
    <Loaded query={rounds}>
      {(list) => {
        const open = list.filter((r) => r.status !== "draft");
        return open.length ? (
          open.map((r) => <RoundSeats key={r.id} schoolId={schoolId} roundId={r.id} name={r.name} />)
        ) : (
          <EmptyState>{t("admissions.list.noRound")}</EmptyState>
        );
      }}
    </Loaded>
  );
}

function RoundSeats({ schoolId, roundId, name }: { schoolId: string; roundId: string; name: string }) {
  const { t } = useTranslation();
  const seats = useAdmissionData(["seats", roundId], () =>
    send(api.GET("/admission-rounds/{round_id}/seats", { params: { path: { round_id: roundId } } })),
  );
  return (
    <Section title={name}>
      <Loaded query={seats}>
        {(list) => (
          <ul className="plain">
            {list.map((s) => (
              <li key={s.round_class_id}>
                <span>
                  <Link to={`/applications/classes/${s.round_class_id}?school=${schoolId}`}>{s.class_name}</Link>
                  <span className="hint">{t("admissions.places.summary", { ...s })}</span>
                </span>
                <span>{t("admissions.places.free", { count: s.free })}</span>
              </li>
            ))}
          </ul>
        )}
      </Loaded>
    </Section>
  );
}

/** One class: choose who gets a place, the waiting list, and the draw. */
export function ClassPlaces() {
  const { t } = useTranslation();
  const id = useParams().id ?? "";
  const schoolId = useSearchParams()[0].get("school") ?? "";
  const rounds = useRounds(schoolId);
  const { can } = usePermissions();
  return (
    <Loaded query={rounds}>
      {(list) => {
        const round = list.find((r) => r.classes.some((c) => c.id === id));
        const chosen = round?.classes.find((c) => c.id === id);
        if (!round || !chosen) return <NotFound />;
        const decides = can("admission.decide", schoolId, round.campus_id);
        return (
          <Page
            title={`${chosen.class_name}, ${round.name}`}
            actions={<LinkButton to={`/applications/places?school=${schoolId}`}>{t("admissions.places.back")}</LinkButton>}
          >
            <Applicants schoolId={schoolId} classId={id} decides={decides} />
            {chosen.steps_on && <Steps schoolId={schoolId} campusId={round.campus_id} classId={id} />}
            <WaitingList classId={id} decides={decides} />
            <Draws classId={id} decides={decides} />
          </Page>
        );
      }}
    </Loaded>
  );
}

function Applicants({ schoolId, classId, decides }: { schoolId: string; classId: string; decides: boolean }) {
  const { t } = useTranslation();
  const [picked, setPicked] = useState<string[]>([]);
  const [deciding, setDeciding] = useState(false);
  const [byResult, setByResult] = useState(false);
  const pages = usePages<ApplicationLine>([ADMISSIONS, "class", classId], (cursor) =>
    send(
      api.GET("/admissions/schools/{school_id}/applications", {
        params: { path: { school_id: schoolId }, query: { round_class_id: classId, cursor } },
      }),
    ),
  );
  const open = (r: ApplicationLine) => ["received", "waiting_list", "offered", "not_selected"].includes(r.state);
  const everyone = pages.data?.pages.flatMap((p) => p.items) ?? [];
  const results = everyone.some((r) => r.result !== null);
  // Highest marks first. Words and absences follow. A person still decides (Story 7).
  const marks = (r: ApplicationLine) => Number.parseFloat(r.result ?? "") || -1;
  const sorted =
    byResult && pages.data
      ? { ...pages, data: { ...pages.data, pages: [{ items: [...everyone].sort((a, b) => marks(b) - marks(a)), next_cursor: null }] } }
      : pages;
  return (
    <Section title={t("admissions.list.title")}>
      {results && <CheckField label={t("admissions.steps.sort")} isSelected={byResult} onChange={setByResult} />}
      <Table
        label={t("admissions.list.title")}
        pages={sorted}
        rowKey={(r) => r.id}
        empty={t("admissions.places.nobody")}
        columns={[
          {
            title: t("admissions.list.number"),
            cell: (r) => <Link to={`/applications/${r.id}`}>{r.number}</Link>,
          },
          {
            title: t("apply.child.full_name"),
            cell: (r) =>
              decides && open(r) ? (
                <CheckField
                  label={r.full_name}
                  isSelected={picked.includes(r.id)}
                  onChange={(on) => setPicked(on ? [...picked, r.id] : picked.filter((p) => p !== r.id))}
                />
              ) : (
                r.full_name
              ),
          },
          { title: t("admissions.list.state"), cell: (r) => <Status value={r.state} /> },
          ...(results ? [{ title: t("admissions.steps.result"), cell: (r: ApplicationLine) => r.result }] : []),
        ]}
      />
      {decides && (
        <div className="actions">
          <Button kind="primary" isDisabled={!picked.length} onPress={() => setDeciding(true)}>
            {t("admissions.places.decideChosen", { count: picked.length })}
          </Button>
        </div>
      )}
      {deciding && (
        <DecideDialog
          schoolId={schoolId}
          ids={picked}
          onClose={() => {
            setDeciding(false);
            setPicked([]);
          }}
        />
      )}
    </Section>
  );
}

function WaitingList({ classId, decides }: { classId: string; decides: boolean }) {
  const { t } = useTranslation();
  const params = { path: { round_class_id: classId } };
  const list = useAdmissionData(["waiting", classId], () => send(api.GET("/admission-classes/{round_class_id}/waiting-list", { params })));
  const [order, setOrder] = useState<string[] | null>(null);
  const save = useAction(
    (application_ids: string[], reason: string) =>
      send(api.PUT("/admission-classes/{round_class_id}/waiting-list", { params, body: { application_ids, reason } })),
    { refresh: [ADMISSIONS], success: t("admissions.saved"), onDone: () => setOrder(null) },
  );
  return (
    <Section title={t("admissions.places.waiting")}>
      <Loaded query={list}>
        {(lines) => {
          const ids = lines.map((l) => l.id);
          const up = (id: string, i: number) => {
            const next = ids.filter((other) => other !== id);
            next.splice(i - 1, 0, id);
            setOrder(next);
          };
          return lines.length ? (
            <ol>
              {lines.map((l, i) => (
                <li key={l.id}>
                  <Link to={`/applications/${l.id}`}>
                    {l.full_name}, {l.number}
                  </Link>{" "}
                  {decides && i > 0 && (
                    <Button kind="quiet" aria-label={t("admissions.places.upNamed", { name: l.full_name })} onPress={() => up(l.id, i)}>
                      {t("admissions.places.up")}
                    </Button>
                  )}
                </li>
              ))}
            </ol>
          ) : (
            <EmptyState>{t("admissions.places.noWaiting")}</EmptyState>
          );
        }}
      </Loaded>
      {order && (
        <ConfirmDialog
          title={t("admissions.places.change")}
          action={t("admissions.save")}
          askReason
          pending={save.pending}
          error={save.error}
          onConfirm={(reason) => void save.run(order, reason)}
          onClose={() => setOrder(null)}
        >
          <p>{t("admissions.places.changeHint")}</p>
        </ConfirmDialog>
      )}
    </Section>
  );
}

function Draws({ classId, decides }: { classId: string; decides: boolean }) {
  const { t } = useTranslation();
  const dates = useDates();
  const params = { path: { round_class_id: classId } };
  const draws = useAdmissionData(["draws", classId], () => send(api.GET("/admission-classes/{round_class_id}/draws", { params })));
  const [holding, setHolding] = useState(false);
  const hold = useAction(
    (reason: string) => send(api.POST("/admission-classes/{round_class_id}/draws", { params, body: { reason: reason || undefined } })),
    { refresh: [ADMISSIONS], success: t("admissions.saved"), onDone: () => setHolding(false) },
  );
  const again = (draws.data?.length ?? 0) > 0;
  return (
    <Section title={t("admissions.places.draw")}>
      <p className="hint">{t("admissions.places.drawHint")}</p>
      <Loaded query={draws}>
        {(list) =>
          list.map((d, i) => (
            <div key={d.id}>
              <Notice>
                <p>{t("admissions.places.drawn", { number: i + 1, name: d.by, date: dates.date(d.at.slice(0, 10)) })}</p>
                {d.reason && <p>{d.reason}</p>}
              </Notice>
              <ol>
                {d.participants.map((p) => (
                  <li key={p}>{p}</li>
                ))}
              </ol>
            </div>
          ))
        }
      </Loaded>
      {decides && (
        <div>
          <Button onPress={() => setHolding(true)}>{t("admissions.places.hold")}</Button>
        </div>
      )}
      {holding && (
        <ConfirmDialog
          title={t("admissions.places.hold")}
          action={t("admissions.places.hold")}
          askReason={again}
          pending={hold.pending}
          error={hold.error}
          onConfirm={(reason) => void hold.run(reason)}
          onClose={() => setHolding(false)}
        >
          <p>{t("admissions.places.holdHint")}</p>
        </ConfirmDialog>
      )}
    </Section>
  );
}
