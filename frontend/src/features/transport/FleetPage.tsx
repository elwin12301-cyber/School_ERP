import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type Crew, send, type Vehicle } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, CheckField, Dialog, EmptyState, FieldGroup, Form, Section, SelectField, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { inRupees, toPaise, useMoney } from "../fees/data";
import type { useStudentSchools } from "../students/data";
import { SchoolPage, today, TRANSPORT, useTransport } from "./data";

type Found = ReturnType<typeof useStudentSchools>;
const CHECKS = ["gps", "camera", "speed_governor", "attendant"] as const;

/** Vehicles, crew, their papers, work on vehicles and trouble on the road (stories 1, 5 and 6). */
export function FleetPage() {
  return (
    <SchoolPage title="transport.fleet.title" code="transport.view">
      {(found, schoolId) => <Fleet found={found} schoolId={schoolId} />}
    </SchoolPage>
  );
}

function Fleet({ found, schoolId }: { found: Found; schoolId: string }) {
  const { can, canAnywhere } = usePermissions();
  const manage = can("transport.manage", schoolId) || found.campuses.some((c) => can("transport.manage", schoolId, c.id));
  return (
    <>
      <Papers schoolId={schoolId} manage={manage} />
      <Vehicles found={found} schoolId={schoolId} manage={manage} />
      <CrewList found={found} schoolId={schoolId} manage={manage} />
      <Events schoolId={schoolId} manage={manage} />
      {canAnywhere("transport.location") && <Places schoolId={schoolId} />}
    </>
  );
}

const useVehicles = (school_id: string) =>
  useTransport(["vehicles", school_id], () =>
    send(api.GET("/transport/schools/{school_id}/vehicles", { params: { path: { school_id } } })),
  );

const useCrew = (school_id: string) =>
  useTransport(["crew", school_id], () => send(api.GET("/transport/schools/{school_id}/crew", { params: { path: { school_id } } })));

function Papers({ schoolId, manage }: { schoolId: string; manage: boolean }) {
  const { t } = useTranslation();
  const dates = useDates();
  const vehicles = useVehicles(schoolId);
  const crew = useCrew(schoolId);
  const [adding, setAdding] = useState(false);
  const papers = useTransport(["papers", schoolId], () =>
    send(api.GET("/transport/schools/{school_id}/papers", { params: { path: { school_id: schoolId } } })),
  );
  const owners = [
    ...(vehicles.data?.items ?? []).map((v) => ({ value: `vehicle:${v.id}`, label: v.registration })),
    ...(crew.data?.items ?? []).map((c) => ({ value: `crew:${c.id}`, label: c.name })),
  ];
  return (
    <Section title={t("transport.papers.title")}>
      <Loaded query={papers}>
        {(found) =>
          found.items.length ? (
            <ul className="lines">
              {found.items.map((p) => (
                <li key={p.id}>
                  {t("transport.papers.line", { owner: p.owner, kind: p.kind, date: dates.date(p.ends_on) })}
                  {p.ends_on < today() && <strong> {t("transport.papers.ended")}</strong>}
                  {manage && <PaperFile id={p.id} name={`${p.owner}, ${p.kind}`} has={p.has_file} />}
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState>{t("transport.papers.none")}</EmptyState>
          )
        }
      </Loaded>
      {manage && owners.length > 0 && <Button onPress={() => setAdding(true)}>{t("transport.papers.add")}</Button>}
      {adding && <PaperForm schoolId={schoolId} owners={owners} onClose={() => setAdding(false)} />}
    </Section>
  );
}

function PaperFile({ id, name, has }: { id: string; name: string; has: boolean }) {
  const { t } = useTranslation();
  const attach = useAction(
    (file: File) => {
      const body = new FormData();
      body.append("file", file);
      return send(
        api.PUT("/transport/papers/{paper_id}/file", {
          params: { path: { paper_id: id } },
          body: body as never,
          bodySerializer: (b) => b as unknown as FormData,
        }),
      );
    },
    { refresh: [TRANSPORT], success: t("transport.saved") },
  );
  return (
    <span className="actions">
      {has && <a href={`/api/v1/transport/papers/${id}/file`}>{t("transport.papers.open", { name })}</a>}
      <label>
        {t("transport.papers.attach", { name })}
        <input
          type="file"
          accept="application/pdf,image/*"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) void attach.run(file);
          }}
        />
      </label>
      {attach.error && <span className="field-error">{attach.error.message}</span>}
    </span>
  );
}

function PaperForm({ schoolId, owners, onClose }: { schoolId: string; owners: { value: string; label: string }[]; onClose: () => void }) {
  const { t } = useTranslation();
  const [owner, setOwner] = useState(owners[0]?.value ?? "");
  const save = useAction(
    (v: Record<string, string>) => {
      const [kind, id] = owner.split(":");
      return send(
        api.POST("/transport/schools/{school_id}/papers", {
          params: { path: { school_id: schoolId } },
          body: {
            vehicle_id: kind === "vehicle" ? id : null,
            crew_id: kind === "crew" ? id : null,
            kind: v.kind ?? "",
            number: v.number || null,
            ends_on: v.ends_on ?? "",
          },
        }),
      );
    },
    { refresh: [TRANSPORT], success: t("transport.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t("transport.papers.add")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <SelectField label={t("transport.papers.owner")} value={owner} onChange={(e) => setOwner(e.target.value)} options={owners} />
        <TextField name="kind" label={t("transport.papers.kind")} isRequired maxLength={60} />
        <TextField name="number" label={t("transport.papers.number")} maxLength={60} />
        <TextField name="ends_on" type="date" label={t("transport.papers.endsOn")} isRequired />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("common.save")}
          </Button>
        </div>
      </Form>
    </Dialog>
  );
}

function Vehicles({ found, schoolId, manage }: { found: Found; schoolId: string; manage: boolean }) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState<Vehicle | "new" | null>(null);
  const [work, setWork] = useState<Vehicle | null>(null);
  return (
    <Section title={t("transport.vehicles.title")}>
      <Loaded query={useVehicles(schoolId)}>
        {(list) =>
          list.items.length ? (
            <ul className="lines">
              {list.items.map((v) => (
                <li key={v.id}>
                  {t("transport.vehicles.line", { number: v.registration, count: v.seats })}
                  {v.off_road && <strong> {t("transport.vehicles.offRoad")}</strong>}
                  {v.papers_due > 0 && <strong> {t("transport.papersDue")}</strong>}
                  <span className="actions">
                    <Button onPress={() => setWork(v)}>{t("transport.vehicles.work", { number: v.registration })}</Button>
                    {manage && <Button onPress={() => setEditing(v)}>{t("transport.change", { name: v.registration })}</Button>}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState>{t("transport.vehicles.none")}</EmptyState>
          )
        }
      </Loaded>
      {manage && <Button onPress={() => setEditing("new")}>{t("transport.vehicles.add")}</Button>}
      {editing && (
        <VehicleForm found={found} schoolId={schoolId} now={editing === "new" ? null : editing} onClose={() => setEditing(null)} />
      )}
      {work && <Work vehicle={work} manage={manage} onClose={() => setWork(null)} />}
    </Section>
  );
}

function VehicleForm({ found, schoolId, now, onClose }: { found: Found; schoolId: string; now: Vehicle | null; onClose: () => void }) {
  const { t } = useTranslation();
  const [campus, setCampus] = useState(now?.campus_id ?? found.campuses[0]?.id ?? "");
  const [hired, setHired] = useState(now?.hired ?? false);
  const [offRoad, setOffRoad] = useState(now?.off_road ?? false);
  const [checks, setChecks] = useState<string[]>(now?.checks ?? []);
  const save = useAction(
    (v: Record<string, string>) => {
      const body = {
        campus_id: campus,
        registration: v.registration ?? "",
        seats: Number(v.seats),
        hired,
        contractor: hired ? v.contractor || null : null,
        off_road: offRoad,
        checks: checks as (typeof CHECKS)[number][],
        version: now?.version ?? 0,
      };
      return now
        ? send(api.PUT("/transport/vehicles/{vehicle_id}", { params: { path: { vehicle_id: now.id } }, body }))
        : send(api.POST("/transport/schools/{school_id}/vehicles", { params: { path: { school_id: schoolId } }, body }));
    },
    { refresh: [TRANSPORT], success: t("transport.saved"), onDone: onClose },
  );
  return (
    <Dialog title={now ? t("transport.change", { name: now.registration }) : t("transport.vehicles.add")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <SelectField
          label={t("transport.campus")}
          value={campus}
          onChange={(e) => setCampus(e.target.value)}
          options={found.campuses.map((c) => ({ value: c.id, label: c.name }))}
        />
        <TextField name="registration" label={t("transport.vehicles.number")} defaultValue={now?.registration} isRequired maxLength={60} />
        <TextField name="seats" type="number" label={t("transport.vehicles.seats")} defaultValue={String(now?.seats ?? "")} isRequired />
        <CheckField label={t("transport.vehicles.hired")} isSelected={hired} onChange={setHired} />
        {hired && <TextField name="contractor" label={t("transport.vehicles.contractor")} defaultValue={now?.contractor ?? ""} maxLength={100} />}
        <CheckField label={t("transport.vehicles.isOffRoad")} isSelected={offRoad} onChange={setOffRoad} />
        <FieldGroup legend={t("transport.vehicles.checks")} errorName="checks">
          {CHECKS.map((c) => (
            <CheckField
              key={c}
              label={t(`transport.checks.${c}`)}
              isSelected={checks.includes(c)}
              onChange={(on) => setChecks(on ? [...checks, c] : checks.filter((x) => x !== c))}
            />
          ))}
        </FieldGroup>
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("common.save")}
          </Button>
        </div>
      </Form>
    </Dialog>
  );
}

function Work({ vehicle, manage, onClose }: { vehicle: Vehicle; manage: boolean; onClose: () => void }) {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const path = { vehicle_id: vehicle.id };
  const [kind, setKind] = useState<"service" | "repair">("service");
  const done = useTransport(["work", vehicle.id], () =>
    send(api.GET("/transport/vehicles/{vehicle_id}/maintenance", { params: { path } })),
  );
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/transport/vehicles/{vehicle_id}/maintenance", {
          params: { path },
          body: { on: v.on ?? "", kind, what: v.what ?? "", cost: toPaise(v.cost) ?? -1, next_due_on: v.next_due_on || null },
        }),
      ),
    { refresh: [TRANSPORT], success: t("transport.saved") },
  );
  const device = useAction(
    (v: Record<string, string>) =>
      send(api.PUT("/transport/vehicles/{vehicle_id}/device", { params: { path }, body: { device_id: v.device_id || null } })),
    { refresh: [TRANSPORT], success: t("transport.saved") },
  );
  return (
    <Dialog title={t("transport.vehicles.work", { number: vehicle.registration })} onClose={onClose}>
      <Loaded query={done}>
        {(list) => (
          <ul className="lines">
            {list.items.map((m) => (
              <li key={m.id}>
                {t("transport.work.line", { date: dates.date(m.on), what: m.what, cost: money(m.cost) })}
                {m.next_due_on && <span> {t("transport.work.next", { date: dates.date(m.next_due_on) })}</span>}
              </li>
            ))}
          </ul>
        )}
      </Loaded>
      {manage && (
        <>
          <Form label={t("transport.work.add")} error={save.error} onSubmit={(v) => void save.run(v)}>
            <h3>{t("transport.work.add")}</h3>
            <SelectField
              label={t("transport.work.kind")}
              value={kind}
              onChange={(e) => setKind(e.target.value as "service" | "repair")}
              options={(["service", "repair"] as const).map((k) => ({ value: k, label: t(`transport.work.kinds.${k}`) }))}
            />
            <TextField name="on" type="date" label={t("transport.work.on")} defaultValue={today()} isRequired />
            <TextField name="what" label={t("transport.work.what")} isRequired maxLength={1000} />
            <TextField name="cost" label={t("transport.work.cost")} defaultValue={inRupees(0)} isRequired inputMode="decimal" />
            <TextField name="next_due_on" type="date" label={t("transport.work.nextDue")} />
            <div className="actions">
              <Button type="submit" isPending={save.pending}>
                {t("transport.work.save")}
              </Button>
            </div>
          </Form>
          <Form label={t("transport.device.title")} error={device.error} onSubmit={(v) => void device.run(v)}>
            <h3>{t("transport.device.title")}</h3>
            <TextField name="device_id" label={t("transport.device.id")} hint={t("transport.device.hint")} maxLength={60} />
            <div className="actions">
              <Button type="submit" isPending={device.pending}>
                {t("transport.device.save")}
              </Button>
            </div>
          </Form>
        </>
      )}
    </Dialog>
  );
}

function CrewList({ found, schoolId, manage }: { found: Found; schoolId: string; manage: boolean }) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState<Crew | "new" | null>(null);
  return (
    <Section title={t("transport.crew.title")}>
      <Loaded query={useCrew(schoolId)}>
        {(list) =>
          list.items.length ? (
            <ul className="lines">
              {list.items.map((c) => (
                <li key={c.id}>
                  {t("transport.crew.line", { name: c.name, kind: t(`transport.crew.kinds.${c.kind}`) })}
                  {c.status === "inactive" && <span> {t("transport.inactive")}</span>}
                  {c.papers_due > 0 && <strong> {t("transport.papersDue")}</strong>}
                  {manage && (
                    <span className="actions">
                      <Licence crew={c} />
                      <Button onPress={() => setEditing(c)}>{t("transport.change", { name: c.name })}</Button>
                    </span>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState>{t("transport.crew.none")}</EmptyState>
          )
        }
      </Loaded>
      {manage && <Button onPress={() => setEditing("new")}>{t("transport.crew.add")}</Button>}
      {editing && (
        <CrewForm found={found} schoolId={schoolId} now={editing === "new" ? null : editing} onClose={() => setEditing(null)} />
      )}
    </Section>
  );
}

function Licence({ crew }: { crew: Crew }) {
  const { t } = useTranslation();
  const [number, setNumber] = useState<string | null>(null);
  const show = useAction(
    () => send(api.POST("/transport/crew/{crew_id}/licence", { params: { path: { crew_id: crew.id } } })),
    { onDone: (found) => setNumber(found.licence_number ?? t("transport.crew.noLicence")) },
  );
  if (number !== null) return <span>{t("transport.crew.licenceIs", { number })}</span>;
  return (
    <Button isPending={show.pending} onPress={() => void show.run()}>
      {t("transport.crew.showLicence", { name: crew.name })}
    </Button>
  );
}

function CrewForm({ found, schoolId, now, onClose }: { found: Found; schoolId: string; now: Crew | null; onClose: () => void }) {
  const { t } = useTranslation();
  const [campus, setCampus] = useState(now?.campus_id ?? found.campuses[0]?.id ?? "");
  const [kind, setKind] = useState(now?.kind ?? "driver");
  const [staff, setStaff] = useState(now?.staff_id ?? "");
  const [user, setUser] = useState(now?.user_id ?? "");
  const [active, setActive] = useState((now?.status ?? "active") === "active");
  const choices = useTransport(["choices", schoolId], () =>
    send(api.GET("/transport/schools/{school_id}/crew-choices", { params: { path: { school_id: schoolId } } })),
  );
  const save = useAction(
    (v: Record<string, string>) => {
      const body = {
        campus_id: campus,
        kind,
        staff_id: staff || null,
        full_name: staff ? null : v.full_name || null,
        user_id: user || null,
        licence_number: v.licence_number || null,
        status: active ? ("active" as const) : ("inactive" as const),
        version: now?.version ?? 0,
      };
      return now
        ? send(api.PUT("/transport/crew/{crew_id}", { params: { path: { crew_id: now.id } }, body }))
        : send(api.POST("/transport/schools/{school_id}/crew", { params: { path: { school_id: schoolId } }, body }));
    },
    { refresh: [TRANSPORT], success: t("transport.saved"), onDone: onClose },
  );
  return (
    <Dialog title={now ? t("transport.change", { name: now.name }) : t("transport.crew.add")} onClose={onClose}>
      <Loaded query={choices}>
        {(c) => (
          <Form error={save.error} onSubmit={(v) => void save.run(v)}>
            <SelectField
              label={t("transport.campus")}
              value={campus}
              onChange={(e) => setCampus(e.target.value)}
              options={found.campuses.map((x) => ({ value: x.id, label: x.name }))}
            />
            <SelectField
              label={t("transport.crew.kind")}
              value={kind}
              onChange={(e) => setKind(e.target.value as "driver" | "attendant")}
              options={(["driver", "attendant"] as const).map((k) => ({ value: k, label: t(`transport.crew.kinds.${k}`) }))}
            />
            <SelectField
              label={t("transport.crew.staff")}
              name="staff_id"
              value={staff}
              onChange={(e) => {
                setStaff(e.target.value);
                setUser(c.staff.find((s) => s.staff_id === e.target.value)?.user_id ?? "");
              }}
              options={[{ value: "", label: t("transport.crew.hired") }, ...c.staff.map((s) => ({ value: s.staff_id, label: s.name }))]}
            />
            {!staff && <TextField name="full_name" label={t("transport.crew.name")} defaultValue={now?.full_name ?? ""} isRequired maxLength={100} />}
            <SelectField
              label={t("transport.crew.account")}
              hint={t("transport.crew.accountHint")}
              name="user_id"
              value={user}
              onChange={(e) => setUser(e.target.value)}
              options={[{ value: "", label: t("transport.none") }, ...c.accounts.map((a) => ({ value: a.user_id, label: a.name }))]}
            />
            <TextField name="licence_number" label={t("transport.crew.licence")} hint={now ? t("transport.crew.licenceKeep") : undefined} maxLength={60} />
            <CheckField label={t("transport.crew.active")} isSelected={active} onChange={setActive} />
            <div className="actions">
              <Button type="submit" kind="primary" isPending={save.pending}>
                {t("common.save")}
              </Button>
            </div>
          </Form>
        )}
      </Loaded>
    </Dialog>
  );
}

const KINDS = ["breakdown", "accident", "safety", "other"] as const;

function Events({ schoolId, manage }: { schoolId: string; manage: boolean }) {
  const { t } = useTranslation();
  const dates = useDates();
  const vehicles = useVehicles(schoolId);
  const [kind, setKind] = useState<(typeof KINDS)[number]>("breakdown");
  const [vehicle, setVehicle] = useState("");
  const [adding, setAdding] = useState(false);
  const events = useTransport(["events", schoolId], () =>
    send(api.GET("/transport/schools/{school_id}/events", { params: { path: { school_id: schoolId } } })),
  );
  const save = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/transport/schools/{school_id}/events", {
          params: { path: { school_id: schoolId } },
          body: {
            kind,
            vehicle_id: vehicle || null,
            at: new Date(v.at ?? "").toISOString(),
            what: v.what ?? "",
            action: v.action ?? "",
            told: v.told ?? "",
          },
        }),
      ),
    { refresh: [TRANSPORT], success: t("transport.saved"), onDone: () => setAdding(false) },
  );
  return (
    <Section title={t("transport.events.title")}>
      <Loaded query={events}>
        {(list) =>
          list.items.length ? (
            <ul className="lines">
              {list.items.map((e) => (
                <li key={e.id}>
                  <strong>
                    {t(`transport.events.kinds.${e.kind}`)}, {dates.long(e.at)}
                  </strong>
                  <p>{e.what}</p>
                  <p>{t("transport.events.done", { action: e.action, told: e.told, by: e.by })}</p>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState>{t("transport.events.none")}</EmptyState>
          )
        }
      </Loaded>
      {manage && <Button onPress={() => setAdding(true)}>{t("transport.events.add")}</Button>}
      {adding && (
        <Dialog title={t("transport.events.add")} onClose={() => setAdding(false)}>
          <Form error={save.error} onSubmit={(v) => void save.run(v)}>
            <SelectField
              label={t("transport.events.kind")}
              value={kind}
              onChange={(e) => setKind(e.target.value as (typeof KINDS)[number])}
              options={KINDS.map((k) => ({ value: k, label: t(`transport.events.kinds.${k}`) }))}
            />
            <SelectField
              label={t("transport.events.vehicle")}
              value={vehicle}
              onChange={(e) => setVehicle(e.target.value)}
              options={[{ value: "", label: t("transport.none") }, ...(vehicles.data?.items ?? []).map((v) => ({ value: v.id, label: v.registration }))]}
            />
            <TextField name="at" type="datetime-local" label={t("transport.events.at")} isRequired />
            <TextField name="what" label={t("transport.events.what")} isRequired maxLength={1000} />
            <TextField name="action" label={t("transport.events.action")} isRequired maxLength={1000} />
            <TextField name="told" label={t("transport.events.told")} isRequired maxLength={1000} />
            <div className="actions">
              <Button type="submit" kind="primary" isPending={save.pending}>
                {t("common.save")}
              </Button>
            </div>
          </Form>
        </Dialog>
      )}
    </Section>
  );
}

function Places({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const dates = useDates();
  const places = useTransport(["positions", schoolId], () =>
    send(api.GET("/transport/schools/{school_id}/positions", { params: { path: { school_id: schoolId } } })),
  );
  return (
    <Section title={t("transport.places.title")}>
      <p className="hint">{t("transport.places.hint")}</p>
      <Loaded query={places}>
        {(list) => (
          <ul className="lines">
            {list.items
              .filter((p) => p.device_id)
              .map((p) => (
                <li key={p.vehicle_id}>
                  {p.seen_at && p.latitude !== null && p.longitude !== null
                    ? t("transport.places.line", {
                        number: p.registration,
                        latitude: p.latitude.toFixed(5),
                        longitude: p.longitude.toFixed(5),
                        time: dates.long(p.seen_at),
                      })
                    : t("transport.places.unknown", { number: p.registration })}
                  {p.old && p.seen_at && <strong> {t("transport.places.old")}</strong>}
                </li>
              ))}
          </ul>
        )}
      </Loaded>
      <Button onPress={() => void places.refetch()}>{t("transport.places.again")}</Button>
    </Section>
  );
}
