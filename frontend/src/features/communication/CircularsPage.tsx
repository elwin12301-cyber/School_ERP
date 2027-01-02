import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { ApiError, type Circular, type CircularAudience, type Reached, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  CheckField,
  Dialog,
  FieldGroup,
  Form,
  LinkButton,
  Loading,
  Notice,
  Page,
  Section,
  SelectField,
  Table,
  TextField,
  usePages,
} from "../../components";
import { Loaded, useSections, useYears, usualYear } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useSectionName, useStudentSchools } from "../students/data";
import { COMM, TextArea, useCommData } from "./data";

type Campus = { id: string; name: string };

/** Writing, approving and following circulars and alerts (stories 1 and 2). */
export function CircularsPage() {
  const { t } = useTranslation();
  const { canAnywhere, can } = usePermissions();
  const wide = useStudentSchools("circular.send");
  const own = useStudentSchools("circular.section");
  const found = canAnywhere("circular.send") ? wide : own;
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page
      title={t("comm.circulars.title")}
      actions={
        can("message.setup", found.school.id) ? (
          <LinkButton to={`/circulars/setup?school=${found.school.id}`}>{t("comm.setup.title")}</LinkButton>
        ) : undefined
      }
    >
      <SchoolChoice found={found} />
      <School key={found.school.id} schoolId={found.school.id} campuses={found.campuses} />
    </Page>
  );
}

function School({ schoolId, campuses }: { schoolId: string; campuses: Campus[] }) {
  const { t } = useTranslation();
  const [writing, setWriting] = useState(false);
  const [shown, setShown] = useState<Circular | null>(null);
  const pages = usePages<Circular>([COMM, "circulars", schoolId], (cursor) =>
    send(
      api.GET("/comm/schools/{school_id}/circulars", {
        params: { path: { school_id: schoolId }, query: { cursor } },
      }),
    ),
  );
  if (pages.error instanceof ApiError && pages.error.status === 404) {
    return <Notice>{t("comm.circulars.off")}</Notice>;
  }
  return (
    <>
      <div>
        <Button kind="primary" onPress={() => setWriting(true)}>
          {t("comm.circulars.write")}
        </Button>
      </div>
      {writing && <Write schoolId={schoolId} campuses={campuses} onClose={() => setWriting(false)} onSaved={setShown} />}
      <Rows pages={pages} onOpen={setShown} />
      {shown && <One key={shown.id} id={shown.id} />}
    </>
  );
}

function Rows({ pages, onOpen }: { pages: ReturnType<typeof usePages<Circular>>; onOpen: (row: Circular) => void }) {
  const { t } = useTranslation();
  const dates = useDates();
  return (
    <Table
      label={t("comm.circulars.title")}
      pages={pages}
      rowKey={(r) => r.id}
      empty={t("comm.circulars.none")}
      columns={[
        { title: t("comm.circulars.subject"), cell: (r) => r.texts[0]?.title },
        { title: t("comm.circulars.kind"), cell: (r) => t(`comm.kinds.${r.kind}`) },
        {
          title: t("comm.circulars.status"),
          cell: (r) => [t(`comm.states.${r.status}`), r.sent_at && dates.long(r.sent_at)].filter(Boolean).join(", "),
        },
        {
          title: t("comm.circulars.action"),
          cell: (r) => (
            <Button aria-label={t("comm.circulars.openOf", { title: r.texts[0]?.title })} onPress={() => onOpen(r)}>
              {t("comm.circulars.open")}
            </Button>
          ),
        },
      ]}
    />
  );
}

type Draft = { kind: "circular" | "alert"; to: CircularAudience["to"]; ids: string[]; staffToo: boolean };

function Write({
  schoolId,
  campuses,
  onClose,
  onSaved,
}: {
  schoolId: string;
  campuses: Campus[];
  onClose: () => void;
  onSaved: (row: Circular) => void;
}) {
  const { t } = useTranslation();
  const { can, canAnywhere } = usePermissions();
  const wide = canAnywhere("circular.send");
  const [draft, setDraft] = useState<Draft>({ kind: "circular", to: "sections", ids: [], staffToo: false });
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [answer, setAnswer] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const audience = { to: draft.to, ids: draft.ids, staff_too: draft.staffToo };
  const ready = draft.to === "school" || draft.to === "staff" || draft.ids.length > 0;
  const count = useCommData(
    ["count", schoolId, audience],
    () =>
      send(api.POST("/comm/schools/{school_id}/circular-count", { params: { path: { school_id: schoolId } }, body: audience })),
    ready,
  );
  const save = useAction(
    async () => {
      const made = await send(
        api.POST("/comm/schools/{school_id}/circulars", {
          params: { path: { school_id: schoolId } },
          body: {
            kind: draft.kind,
            audience,
            texts: [{ language: "en", title, body }],
            answer_wanted: answer,
          },
        }),
      );
      if (file) {
        const data = new FormData();
        data.append("file", file);
        const path = { circular_id: made.id };
        // The generated type describes a JSON body; a file goes as a form.
        await send(api.PUT("/comm/circulars/{circular_id}/file", { params: { path }, body: data as never, bodySerializer: (b) => b as never }));
      }
      return made;
    },
    {
      refresh: [COMM],
      success: t("comm.circulars.saved"),
      onDone: (made) => {
        onSaved(made);
        onClose();
      },
    },
  );
  const tos: CircularAudience["to"][] = wide
    ? ["sections", "students", "campus", "school", "staff"]
    : ["sections", "students"];
  // Only where transport is on and the person sees its routes.
  const routes = useCommData(
    ["routes", schoolId],
    () => send(api.GET("/transport/schools/{school_id}/routes", { params: { path: { school_id: schoolId } } })),
    wide && canAnywhere("transport.view"),
  );
  if (routes.data?.items.length) tos.push("routes");
  const set = (more: Partial<Draft>) => setDraft((d) => ({ ...d, ...more }));
  return (
    <Dialog title={t("comm.circulars.write")} onClose={onClose}>
      <Form label={t("comm.circulars.write")} error={save.error} onSubmit={() => void save.run()}>
        {can("circular.alert", schoolId) || canAnywhere("circular.alert") ? (
          <SelectField
            label={t("comm.circulars.kind")}
            value={draft.kind}
            onChange={(e) => set({ kind: e.target.value as Draft["kind"] })}
            options={(["circular", "alert"] as const).map((k) => ({ value: k, label: t(`comm.kinds.${k}`) }))}
          />
        ) : null}
        <SelectField
          label={t("comm.circulars.to")}
          value={draft.to}
          onChange={(e) => set({ to: e.target.value as Draft["to"], ids: [] })}
          options={tos.map((v) => ({ value: v, label: t(`comm.audiences.${v}`) }))}
        />
        {draft.to === "campus" && (
          <Choices
            legend={t("comm.audiences.campus")}
            items={campuses.map((c) => ({ id: c.id, label: c.name }))}
            chosen={draft.ids}
            onChange={(ids) => set({ ids })}
          />
        )}
        {draft.to === "sections" && <Sections schoolId={schoolId} wide={wide} chosen={draft.ids} onChange={(ids) => set({ ids })} />}
        {draft.to === "routes" && (
          <Choices
            legend={t("comm.audiences.routes")}
            items={(routes.data?.items ?? []).map((r) => ({ id: r.id, label: r.name }))}
            chosen={draft.ids}
            onChange={(ids) => set({ ids })}
          />
        )}
        {draft.to === "students" && <Students schoolId={schoolId} wide={wide} chosen={draft.ids} onChange={(ids) => set({ ids })} />}
        {(draft.to === "school" || draft.to === "campus") && (
          <CheckField label={t("comm.circulars.staffToo")} isSelected={draft.staffToo} onChange={(staffToo) => set({ staffToo })} />
        )}
        <TextField label={t("comm.circulars.subject")} value={title} onChange={setTitle} isRequired maxLength={150} />
        <TextArea label={t("comm.circulars.text")} value={body} onChange={setBody} max={4000} rows={6} />
        <div className="field">
          <label htmlFor="circular-file">{t("comm.circulars.file")}</label>
          <input id="circular-file" type="file" accept="application/pdf,image/*" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        </div>
        <CheckField label={t("comm.circulars.answer")} isSelected={answer} onChange={setAnswer} />
        {count.data && ready && (
          <Notice>
            <p>{t("comm.circulars.counted", count.data)}</p>
          </Notice>
        )}
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending} isDisabled={!ready}>
            {t("comm.circulars.saveDraft")}
          </Button>
        </div>
      </Form>
    </Dialog>
  );
}

type Chooser = { chosen: string[]; onChange: (ids: string[]) => void };

function Choices({ legend, items, chosen, onChange }: Chooser & { legend: string; items: { id: string; label: string }[] }) {
  return (
    <FieldGroup legend={legend} errorName="ids">
      {items.map((i) => (
        <CheckField
          key={i.id}
          label={i.label}
          isSelected={chosen.includes(i.id)}
          onChange={(on) => onChange(on ? [...chosen, i.id] : chosen.filter((x) => x !== i.id))}
        />
      ))}
    </FieldGroup>
  );
}

/** All sections of the current year for those who write widely, and the own ones for teachers. */
function useSectionItems(schoolId: string, wide: boolean) {
  const name = useSectionName();
  const year = usualYear(useYears(wide ? schoolId : undefined).data ?? []);
  const all = useSections(wide && year ? year.id : "");
  const mine = useCommData(["teaching"], () => send(api.GET("/me/teaching")), !wide);
  if (wide) {
    return (all.data ?? []).map((s) => ({ id: s.id, label: name({ class_name: s.class_name, section_name: s.name }) }));
  }
  const found = new Map((mine.data ?? []).map((w) => [w.section_id, name(w)]));
  return [...found].map(([id, label]) => ({ id, label }));
}

function Sections({ schoolId, wide, chosen, onChange }: Chooser & { schoolId: string; wide: boolean }) {
  const { t } = useTranslation();
  const items = useSectionItems(schoolId, wide);
  return <Choices legend={t("comm.audiences.sections")} items={items} chosen={chosen} onChange={onChange} />;
}

function Students({ schoolId, wide, chosen, onChange }: Chooser & { schoolId: string; wide: boolean }) {
  const { t } = useTranslation();
  const sections = useSectionItems(schoolId, wide);
  const [picked, setPicked] = useState("");
  const section = picked || sections[0]?.id;
  const list = useCommData(
    ["students", section],
    () => send(api.GET("/sections/{section_id}/students", { params: { path: { section_id: section ?? "" } } })),
    Boolean(section),
  );
  return (
    <>
      <SelectField
        label={t("comm.audiences.sections")}
        value={section ?? ""}
        onChange={(e) => setPicked(e.target.value)}
        options={sections.map((s) => ({ value: s.id, label: s.label }))}
      />
      <Choices
        legend={t("comm.audiences.students")}
        items={(list.data?.students ?? []).map((s) => ({ id: s.id, label: s.full_name }))}
        chosen={chosen}
        onChange={onChange}
      />
    </>
  );
}

function One({ id }: { id: string }) {
  const client = useQueryClient();
  const query = useCommData(
    ["circular", id],
    () => send(api.GET("/comm/circulars/{circular_id}", { params: { path: { circular_id: id } } })),
    true,
    (row) => row?.status === "sending",
  );
  const status = query.data?.status;
  useEffect(() => {
    if (status === "sent") void client.invalidateQueries({ queryKey: [COMM, "circulars"] });
  }, [client, status]);
  return <Loaded query={query}>{(row) => <Shown row={row} />}</Loaded>;
}

function Shown({ row }: { row: Circular }) {
  const { t } = useTranslation();
  const { canAnywhere } = usePermissions();
  const [reason, setReason] = useState("");
  const path = { circular_id: row.id };
  const body = { version: row.version };
  const sendIt = useAction(() => send(api.POST("/comm/circulars/{circular_id}/send", { params: { path }, body })), {
    refresh: [COMM],
  });
  const approve = useAction(() => send(api.POST("/comm/circulars/{circular_id}/approve", { params: { path }, body })), {
    refresh: [COMM],
    success: t("comm.circulars.approved"),
  });
  const withdraw = useAction(
    () => send(api.POST("/comm/circulars/{circular_id}/withdraw", { params: { path }, body: { ...body, reason } })),
    { refresh: [COMM], success: t("comm.circulars.withdrawn") },
  );
  const error = sendIt.error ?? approve.error;
  const text = row.texts[0];
  return (
    <Section title={text?.title ?? ""}>
      <p className="hint">
        {[t(`comm.kinds.${row.kind}`), t(`comm.audiences.${row.audience.to}`), t(`comm.states.${row.status}`), row.written_by]
          .filter(Boolean)
          .join(", ")}
      </p>
      <p className="prose">{text?.body}</p>
      {row.has_file && (
        <p>
          <a href={`/api/v1/comm/circulars/${row.id}/file`} download>
            {t("comm.news.file", { title: text?.title })}
          </a>
        </p>
      )}
      {row.reason && <Notice>{row.reason}</Notice>}
      {error && <Notice kind="error">{error.message}</Notice>}
      <div className="actions">
        {row.status === "draft" && (
          <Button kind="primary" isPending={sendIt.pending} onPress={() => void sendIt.run()}>
            {row.needs_approval ? t("comm.circulars.ask") : t("comm.circulars.send")}
          </Button>
        )}
        {row.status === "waiting" && canAnywhere("circular.send") && (
          <Button kind="primary" isPending={approve.pending} onPress={() => void approve.run()}>
            {t("comm.circulars.approve")}
          </Button>
        )}
      </div>
      {row.status !== "withdrawn" && row.status !== "draft" && (
        <Form label={t("comm.circulars.withdraw")} error={withdraw.error} onSubmit={() => void withdraw.run()}>
          <TextField label={t("comm.circulars.withdrawReason")} value={reason} onChange={setReason} isRequired minLength={3} maxLength={500} />
          <div className="actions">
            <Button type="submit" kind="danger" isPending={withdraw.pending}>
              {t("comm.circulars.withdraw")}
            </Button>
          </div>
        </Form>
      )}
      {(row.status === "sent" || row.status === "withdrawn") && <Who id={row.id} />}
    </Section>
  );
}

/** Who was told, by which way, and with what result (FR-013). */
function Who({ id }: { id: string }) {
  const { t } = useTranslation();
  const [unreached, setUnreached] = useState(false);
  const pages = usePages<Reached>([COMM, "reached", id, unreached], (cursor) =>
    send(
      api.GET("/comm/circulars/{circular_id}/reached", {
        params: { path: { circular_id: id }, query: { cursor, unreached } },
      }),
    ),
  );
  return (
    <>
      <CheckField label={t("comm.reached.only")} isSelected={unreached} onChange={setUnreached} />
      <Table
        label={t("comm.reached.title")}
        pages={pages}
        rowKey={(r) => r.recipient_id}
        empty={t("comm.reached.none")}
        columns={[
          { title: t("comm.reached.name"), cell: (r) => r.name },
          { title: t("comm.reached.phone"), cell: (r) => r.phone },
          {
            title: t("comm.reached.result"),
            cell: (r) =>
              r.unreached
                ? t("comm.reached.unreached")
                : r.deliveries
                    .map((d) =>
                      [t(`comm.ways.${d.way}`), t(`comm.delivery.${d.status}`), d.reason && t(`comm.reasons.${d.reason}`)]
                        .filter(Boolean)
                        .join(": "),
                    )
                    .join("; ") || t("comm.reached.portal"),
          },
          {
            title: t("comm.reached.seen"),
            cell: (r) =>
              [r.seen ? t("comm.reached.opened") : t("comm.reached.notOpened"), r.answer === true && t("comm.reached.yes"), r.answer === false && t("comm.reached.no")]
                .filter(Boolean)
                .join(", "),
          },
        ]}
      />
    </>
  );
}
