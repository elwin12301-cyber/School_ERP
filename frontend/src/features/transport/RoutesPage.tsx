import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send, type TransportCharged, type TransportRoute } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, Dialog, EmptyState, Form, Notice, Section, SelectField, TextField } from "../../components";
import { Loaded } from "../academics/data";
import type { useStudentSchools } from "../students/data";
import { SchoolPage, today, TRANSPORT, useTransport } from "./data";

type Found = ReturnType<typeof useStudentSchools>;

/** Routes, their stops, and who rides (story 2). */
export function RoutesPage() {
  return (
    <SchoolPage title="transport.routes.title" code="transport.view">
      {(found, schoolId) => <Routes found={found} schoolId={schoolId} />}
    </SchoolPage>
  );
}

function Routes({ found, schoolId }: { found: Found; schoolId: string }) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const manage = can("transport.manage", schoolId) || found.campuses.some((c) => can("transport.manage", schoolId, c.id));
  const [editing, setEditing] = useState<TransportRoute | "new" | null>(null);
  const routes = useTransport(["routes", schoolId], () =>
    send(api.GET("/transport/schools/{school_id}/routes", { params: { path: { school_id: schoolId } } })),
  );
  return (
    <Loaded query={routes}>
      {(list) => (
        <>
          {list.items.length === 0 && <EmptyState>{t("transport.routes.none")}</EmptyState>}
          {list.items.map((r) => (
            <Section key={r.id} title={r.name}>
              <p>
                {r.seats === null
                  ? t("transport.routes.noVehicle", { count: r.students })
                  : t("transport.routes.filled", { count: r.students, seats: r.seats })}
                {r.status === "inactive" && <span> {t("transport.inactive")}</span>}
              </p>
              <ol>
                {r.stops.map((s) => (
                  <li key={s.id}>
                    {t("transport.routes.stopLine", { name: s.name, morning: s.morning_at ?? "-", afternoon: s.afternoon_at ?? "-" })}
                  </li>
                ))}
              </ol>
              {manage && (
                <div className="actions">
                  <Button onPress={() => setEditing(r)}>{t("transport.change", { name: r.name })}</Button>
                  <Stops key={r.version} route={r} />
                </div>
              )}
              <Riders schoolId={schoolId} route={r} manage={manage} />
            </Section>
          ))}
          {manage && <Button onPress={() => setEditing("new")}>{t("transport.routes.add")}</Button>}
          {editing && (
            <RouteForm found={found} schoolId={schoolId} now={editing === "new" ? null : editing} onClose={() => setEditing(null)} />
          )}
        </>
      )}
    </Loaded>
  );
}

function RouteForm({ found, schoolId, now, onClose }: { found: Found; schoolId: string; now: TransportRoute | null; onClose: () => void }) {
  const { t } = useTranslation();
  const path = { school_id: schoolId };
  const [campus, setCampus] = useState(now?.campus_id ?? found.campuses[0]?.id ?? "");
  const [vehicle, setVehicle] = useState(now?.vehicle_id ?? "");
  const [driver, setDriver] = useState(now?.driver_id ?? "");
  const [attendant, setAttendant] = useState(now?.attendant_id ?? "");
  const [status, setStatus] = useState(now?.status ?? "active");
  const vehicles = useTransport(["vehicles", schoolId], () =>
    send(api.GET("/transport/schools/{school_id}/vehicles", { params: { path } })),
  );
  const crew = useTransport(["crew", schoolId], () => send(api.GET("/transport/schools/{school_id}/crew", { params: { path } })));
  const save = useAction(
    (v: Record<string, string>) => {
      const body = {
        campus_id: campus,
        name: v.name ?? "",
        vehicle_id: vehicle || null,
        driver_id: driver || null,
        attendant_id: attendant || null,
        status,
        reason: v.reason || null,
        version: now?.version ?? 0,
      };
      return now
        ? send(api.PUT("/transport/routes/{route_id}", { params: { path: { route_id: now.id } }, body }))
        : send(api.POST("/transport/schools/{school_id}/routes", { params: { path }, body }));
    },
    { refresh: [TRANSPORT], success: t("transport.saved"), onDone: onClose },
  );
  const none = { value: "", label: t("transport.none") };
  const people = (kind: string) => [
    none,
    ...(crew.data?.items ?? []).filter((c) => c.kind === kind && c.campus_id === campus).map((c) => ({ value: c.id, label: c.name })),
  ];
  return (
    <Dialog title={now ? t("transport.change", { name: now.name }) : t("transport.routes.add")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <SelectField
          label={t("transport.campus")}
          value={campus}
          onChange={(e) => setCampus(e.target.value)}
          options={found.campuses.map((c) => ({ value: c.id, label: c.name }))}
        />
        <TextField name="name" label={t("transport.routes.name")} defaultValue={now?.name} isRequired maxLength={100} />
        <SelectField
          label={t("transport.routes.vehicle")}
          name="vehicle_id"
          value={vehicle}
          onChange={(e) => setVehicle(e.target.value)}
          options={[none, ...(vehicles.data?.items ?? []).filter((x) => x.campus_id === campus).map((x) => ({ value: x.id, label: x.registration }))]}
        />
        <SelectField label={t("transport.crew.kinds.driver")} name="driver_id" value={driver} onChange={(e) => setDriver(e.target.value)} options={people("driver")} />
        <SelectField label={t("transport.crew.kinds.attendant")} name="attendant_id" value={attendant} onChange={(e) => setAttendant(e.target.value)} options={people("attendant")} />
        <SelectField
          label={t("transport.routes.status")}
          value={status}
          onChange={(e) => setStatus(e.target.value as "active" | "inactive")}
          options={(["active", "inactive"] as const).map((s) => ({ value: s, label: t(`transport.routes.${s}`) }))}
        />
        <TextField name="reason" label={t("transport.routes.reason")} hint={t("transport.routes.reasonHint")} maxLength={1000} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("common.save")}
          </Button>
        </div>
      </Form>
    </Dialog>
  );
}

type Row = { id: string | null; name: string; morning_at: string; afternoon_at: string; key: string };

function Stops({ route }: { route: TransportRoute }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [rows, setRows] = useState<Row[]>(() =>
    route.stops.map((s) => ({ id: s.id ?? null, name: s.name, morning_at: s.morning_at ?? "", afternoon_at: s.afternoon_at ?? "", key: s.id ?? s.name })),
  );
  const save = useAction(
    () =>
      send(
        api.PUT("/transport/routes/{route_id}/stops", {
          params: { path: { route_id: route.id } },
          body: {
            version: route.version,
            stops: rows.map((r) => ({ id: r.id, name: r.name, morning_at: r.morning_at || null, afternoon_at: r.afternoon_at || null })),
          },
        }),
      ),
    { refresh: [TRANSPORT], success: t("transport.saved"), onDone: () => setOpen(false) },
  );
  const set = (key: string, change: Partial<Row>) => setRows(rows.map((r) => (r.key === key ? { ...r, ...change } : r)));
  return (
    <>
      <Button onPress={() => setOpen(true)}>{t("transport.routes.stops", { name: route.name })}</Button>
      {open && (
        <Dialog title={t("transport.routes.stops", { name: route.name })} onClose={() => setOpen(false)}>
          <Form error={save.error} onSubmit={() => void save.run()}>
            {rows.map((r, i) => (
              <fieldset key={r.key}>
                <legend>{t("transport.routes.stopNumber", { number: i + 1 })}</legend>
                <TextField label={t("transport.routes.stopName", { number: i + 1 })} value={r.name} onChange={(name) => set(r.key, { name })} isRequired maxLength={100} />
                <TextField type="time" label={t("transport.routes.morning", { number: i + 1 })} value={r.morning_at} onChange={(morning_at) => set(r.key, { morning_at })} />
                <TextField type="time" label={t("transport.routes.afternoon", { number: i + 1 })} value={r.afternoon_at} onChange={(afternoon_at) => set(r.key, { afternoon_at })} />
                <Button onPress={() => setRows(rows.filter((x) => x.key !== r.key))}>{t("transport.routes.removeStop", { number: i + 1 })}</Button>
              </fieldset>
            ))}
            <div className="actions">
              <Button onPress={() => setRows([...rows, { id: null, name: "", morning_at: "", afternoon_at: "", key: crypto.randomUUID() }])}>
                {t("transport.routes.addStop")}
              </Button>
              <Button type="submit" kind="primary" isPending={save.pending}>
                {t("transport.routes.saveStops")}
              </Button>
            </div>
          </Form>
        </Dialog>
      )}
    </>
  );
}

function Riders({ schoolId, route, manage }: { schoolId: string; route: TransportRoute; manage: boolean }) {
  const { t } = useTranslation();
  const dates = useDates();
  const [shown, setShown] = useState(false);
  const [adding, setAdding] = useState(false);
  const [done, setDone] = useState<TransportCharged | null>(null);
  const riders = useTransport(
    ["riders", route.id],
    () =>
      send(
        api.GET("/transport/schools/{school_id}/allocations", {
          params: { path: { school_id: schoolId }, query: { route_id: route.id } },
        }),
      ),
    shown,
  );
  const stop = (id: string | null) => route.stops.find((s) => s.id === id)?.name ?? "-";
  const end = useAction(
    (id: string, version: number, on: string) =>
      send(api.POST("/transport/allocations/{allocation_id}/end", { params: { path: { allocation_id: id } }, body: { ends_on: on, version } })),
    { refresh: [TRANSPORT], success: t("transport.saved"), onDone: setDone },
  );
  const [ending, setEnding] = useState<string | null>(null);
  return (
    <>
      <div className="actions">
        <Button onPress={() => setShown(!shown)}>{t(shown ? "transport.riders.hide" : "transport.riders.show", { name: route.name })}</Button>
        {manage && route.stops.length > 0 && <Button onPress={() => setAdding(true)}>{t("transport.riders.add", { name: route.name })}</Button>}
      </div>
      {done && (
        <Notice kind="success">
          <p>{t("transport.riders.charged", { count: done.charged })}</p>
          {done.reversals_asked > 0 && <p>{t("transport.riders.asked", { count: done.reversals_asked })}</p>}
        </Notice>
      )}
      {end.error && <Notice kind="error">{end.error.message}</Notice>}
      {shown && (
        <Loaded query={riders}>
          {(list) =>
            list.items.length ? (
              <ul className="lines">
                {list.items.map((a) => (
                  <li key={a.id}>
                    {t("transport.riders.line", {
                      name: a.student_name,
                      board: stop(a.board_stop_id),
                      leave: stop(a.leave_stop_id),
                      from: dates.date(a.starts_on),
                    })}
                    {a.ends_on && <span> {t("transport.riders.until", { date: dates.date(a.ends_on) })}</span>}
                    {manage && !a.ends_on && ending !== a.id && (
                      <Button onPress={() => setEnding(a.id)}>{t("transport.riders.end", { name: a.student_name })}</Button>
                    )}
                    {ending === a.id && (
                      <Form label={a.student_name} onSubmit={(v) => void end.run(a.id, a.version, v.ends_on ?? "")}>
                        <TextField name="ends_on" type="date" label={t("transport.riders.lastDay")} defaultValue={today()} isRequired />
                        <Button type="submit" isPending={end.pending}>
                          {t("transport.riders.confirmEnd")}
                        </Button>
                      </Form>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState>{t("transport.riders.none")}</EmptyState>
            )
          }
        </Loaded>
      )}
      {adding && (
        <AddRider
          schoolId={schoolId}
          route={route}
          onClose={() => setAdding(false)}
          onDone={(result) => {
            setDone(result);
            setShown(true);
            setAdding(false);
          }}
        />
      )}
    </>
  );
}

type AddProps = { schoolId: string; route: TransportRoute; onClose: () => void; onDone: (result: TransportCharged) => void };

function AddRider({ schoolId, route, onClose, onDone }: AddProps) {
  const { t } = useTranslation();
  const [student, setStudent] = useState("");
  const [board, setBoard] = useState(route.stops[0]?.id ?? "");
  const [leave, setLeave] = useState(route.stops[0]?.id ?? "");
  const [options, setOptions] = useState<{ value: string; label: string }[] | null>(null);
  const search = useAction((v: Record<string, string>) =>
    send(api.POST("/students/search", { body: { text: v.text ?? "", school_id: schoolId, limit: 20 } })).then((found) => {
      setOptions(found.items.map((s) => ({ value: s.id, label: `${s.full_name}, ${s.admission_number}` })));
      setStudent(found.items[0]?.id ?? "");
    }),
  );
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/transport/schools/{school_id}/allocations", {
          params: { path: { school_id: schoolId } },
          body: { student_id: student, route_id: route.id, board_stop_id: board || null, leave_stop_id: leave || null, starts_on: v.starts_on ?? "" },
        }),
      ),
    { refresh: [TRANSPORT], onDone },
  );
  const stops = [{ value: "", label: t("transport.riders.noRide") }, ...route.stops.map((s) => ({ value: s.id ?? "", label: s.name }))];
  return (
    <Dialog title={t("transport.riders.add", { name: route.name })} onClose={onClose}>
      <Form label={t("transport.riders.find")} error={search.error} onSubmit={(v) => void search.run(v)}>
        <TextField name="text" type="search" label={t("transport.riders.find")} isRequired />
        <Button type="submit" isPending={search.pending}>
          {t("transport.riders.search")}
        </Button>
      </Form>
      {options?.length === 0 && <p>{t("transport.riders.notFound")}</p>}
      {options && options.length > 0 && (
        <Form label={t("transport.riders.add", { name: route.name })} error={save.error} onSubmit={(v) => void save.run(v)}>
          <SelectField label={t("transport.riders.student")} name="student_id" value={student} onChange={(e) => setStudent(e.target.value)} options={options} />
          <SelectField label={t("transport.riders.board")} name="board_stop_id" value={board} onChange={(e) => setBoard(e.target.value)} options={stops} />
          <SelectField label={t("transport.riders.leave")} name="leave_stop_id" value={leave} onChange={(e) => setLeave(e.target.value)} options={stops} />
          <TextField name="starts_on" type="date" label={t("transport.riders.from")} defaultValue={today()} isRequired />
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("transport.riders.save")}
          </Button>
        </Form>
      )}
    </Dialog>
  );
}
