import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send, type Trip, type TripSummary } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, EmptyState, Form, Notice, Page, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { today, TRANSPORT, useTransport } from "./data";

/** Marking who got on and off (story 4). The crew see today's trips of their own routes. */
export function TripsPage() {
  const { t } = useTranslation();
  const { canAnywhere } = usePermissions();
  return (
    <Page title={t("transport.trips.title")}>
      {canAnywhere("transport.view") ? <OfficeTrips /> : <MyTrips />}
    </Page>
  );
}

export const useMyTrips = (enabled: boolean) =>
  useTransport(["mine"], () => send(api.GET("/me/trips")), enabled);

function MyTrips() {
  return <Loaded query={useMyTrips(true)}>{(list) => <List trips={list.items} office={false} />}</Loaded>;
}

function OfficeTrips() {
  const { t } = useTranslation();
  const found = useStudentSchools("transport.view");
  const { canAnywhere } = usePermissions();
  const [on, setOn] = useState(today());
  const school = found.school?.id ?? "";
  const trips = useTransport(
    ["trips", school, on],
    () => send(api.GET("/transport/schools/{school_id}/trips", { params: { path: { school_id: school }, query: { on } } })),
    Boolean(school && on),
  );
  return (
    <>
      <SchoolChoice found={found} />
      <TextField type="date" label={t("transport.trips.day")} value={on} onChange={setOn} />
      {school && <Loaded query={trips}>{(list) => <List key={`${school}-${on}`} trips={list.items} office={canAnywhere("transport.manage")} />}</Loaded>}
    </>
  );
}

function List({ trips, office }: { trips: TripSummary[]; office: boolean }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState<Trip | null>(null);
  const start = useAction(
    (trip: TripSummary) => send(api.POST("/transport/trips", { body: { route_id: trip.route_id, on: trip.on, direction: trip.direction } })),
    { refresh: [TRANSPORT], onDone: setOpen },
  );
  if (open) return <OneTrip trip={open} setTrip={setOpen} office={office} />;
  if (!trips.length) return <EmptyState>{t("transport.trips.none")}</EmptyState>;
  return (
    <>
      {start.error && <Notice kind="error">{start.error.message}</Notice>}
      <ul className="lines">
        {trips.map((trip) => {
          const name = t("transport.trips.name", { route: trip.route_name, direction: t(`transport.directions.${trip.direction}`) });
          return (
            <li key={`${trip.route_id}-${trip.direction}`}>
              <strong>{name}</strong> {t("transport.trips.count", { count: trip.students, boarded: trip.boarded })}
              {trip.closed && <span> {t("transport.trips.closed")}</span>}
              <span className="actions">
                <Button isPending={start.pending} onPress={() => void start.run(trip)}>
                  {t("transport.trips.open", { name })}
                </Button>
              </span>
            </li>
          );
        })}
      </ul>
    </>
  );
}

const MARKS = ["boarded", "not_boarded", "handed_over"] as const;

function OneTrip({ trip, setTrip, office }: { trip: Trip; setTrip: (trip: Trip | null) => void; office: boolean }) {
  const { t } = useTranslation();
  const dates = useDates();
  const [reason, setReason] = useState("");
  const path = { trip_id: trip.id };
  const mark = useAction(
    (student_id: string, value: (typeof MARKS)[number]) =>
      send(api.PUT("/transport/trips/{trip_id}/marks", { params: { path }, body: { student_id, mark: value, reason: reason || null } })),
    { refresh: [TRANSPORT], onDone: setTrip },
  );
  const close = useAction(
    () => send(api.POST("/transport/trips/{trip_id}/close", { params: { path }, body: { version: trip.version } })),
    { refresh: [TRANSPORT], success: t("transport.trips.closedNow"), onDone: setTrip },
  );
  const locked = trip.closed && !office;
  return (
    <>
      <Button onPress={() => setTrip(null)}>{t("transport.trips.back")}</Button>
      <h2>
        {t("transport.trips.name", { route: trip.route_name, direction: t(`transport.directions.${trip.direction}`) })}, {dates.date(trip.on)}
      </h2>
      {trip.closed && <Notice>{t(office ? "transport.trips.correct" : "transport.trips.closedNote")}</Notice>}
      {trip.closed && office && <TextField label={t("transport.trips.reason")} value={reason} onChange={setReason} maxLength={500} />}
      {/* A failed save stays on the screen, and pressing the same button again records it once. */}
      {mark.error && (
        <Notice kind="error">
          {mark.error.code === "offline" ? t("transport.trips.notSaved") : mark.error.message}
        </Notice>
      )}
      <ul className="lines">
        {trip.students.map((s) => (
          <li key={s.student_id}>
            <strong>{s.name}</strong> <span>{s.stop}</span>
            {s.absent && <span> {t("transport.trips.absent")}</span>}
            <span> {s.mark ? t("transport.trips.marked", { mark: t(`transport.marks.${s.mark}`), by: s.by }) : t("transport.trips.unmarked")}</span>
            {!locked && (
              <span className="actions" role="group" aria-label={s.name}>
                {MARKS.map((m) => (
                  <Button key={m} kind={s.mark === m ? "primary" : "secondary"} aria-pressed={s.mark === m} onPress={() => void mark.run(s.student_id, m)}>
                    {t(`transport.marks.${m}`)}
                  </Button>
                ))}
              </span>
            )}
          </li>
        ))}
      </ul>
      {!trip.closed && (
        <Form error={close.error} onSubmit={() => void close.run()}>
          <p className="hint">{t("transport.trips.closeHint")}</p>
          <Button type="submit" kind="primary" isPending={close.pending}>
            {t("transport.trips.close")}
          </Button>
        </Form>
      )}
    </>
  );
}
