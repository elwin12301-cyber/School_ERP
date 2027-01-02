import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type LibraryImportResult, type LibraryTitle, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { usePermissions } from "../../app/permissions";
import { Button, EmptyState, Form, Notice, Section, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { toPaise } from "../fees/data";
import { Barcode } from "./barcode";
import { asBase64, LIBRARY, LibraryPlace, type Place, useLibrary } from "./data";

/** Titles, their copies, labels and import (story 1). */
export function CataloguePage() {
  return (
    <LibraryPlace title="library.catalogue.title" code="library.view">
      {(place) => <Catalogue place={place} />}
    </LibraryPlace>
  );
}

function Catalogue({ place }: { place: Place }) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const manage = can("library.manage", place.schoolId);
  const [q, setQ] = useState("");
  const [text, setText] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const found = useLibrary(["titles", place.schoolId, text], () =>
    send(api.GET("/library/schools/{school_id}/titles", { params: { path: { school_id: place.schoolId }, query: { q: text || undefined } } })),
  );
  if (open) return <One place={place} id={open} manage={manage} onClose={() => setOpen(null)} />;
  return (
    <>
      <div className="no-print">
        <Form label={t("library.search")} onSubmit={() => setText(q)}>
          <TextField type="search" label={t("library.catalogue.find")} value={q} onChange={setQ} />
          <Button type="submit">{t("library.search")}</Button>
        </Form>
      </div>
      <Loaded query={found}>
        {(list) =>
          list.items.length ? (
            <ul className="plain">
              {list.items.map((title) => (
                <li key={title.id}>
                  <strong>{title.name}</strong> <span>{title.authors}</span> <span>{title.language}</span>{" "}
                  <span>{t("library.catalogue.free", { free: title.free, count: title.copies })}</span>
                  <span className="actions">
                    <Button onPress={() => setOpen(title.id)}>{t("library.catalogue.open", { name: title.name })}</Button>
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState>{t("library.catalogue.none")}</EmptyState>
          )
        }
      </Loaded>
      {manage && (
        <>
          <Section title={t("library.catalogue.add")}>
            {adding ? (
              <TitleForm schoolId={place.schoolId} onDone={(id) => (setAdding(false), setOpen(id))} />
            ) : (
              <Button onPress={() => setAdding(true)}>{t("library.catalogue.add")}</Button>
            )}
          </Section>
          <Import place={place} />
        </>
      )}
    </>
  );
}

const FIELDS = ["name", "authors", "subject", "language", "isbn", "publisher"] as const;

function TitleForm({ schoolId, title, onDone }: { schoolId: string; title?: LibraryTitle; onDone: (id: string) => void }) {
  const { t } = useTranslation();
  const save = useAction(
    (v: Record<string, string>) => {
      const body = {
        name: v.name ?? "",
        authors: v.authors ?? "",
        subject: v.subject ?? "",
        language: v.language ?? "",
        isbn: v.isbn || null,
        publisher: v.publisher || null,
        version: title?.version ?? 0,
      };
      return title
        ? send(api.PUT("/library/titles/{title_id}", { params: { path: { title_id: title.id } }, body }))
        : send(api.POST("/library/schools/{school_id}/titles", { params: { path: { school_id: schoolId } }, body }));
    },
    { refresh: [LIBRARY], success: t("library.saved"), onDone: (saved) => onDone(saved.id) },
  );
  return (
    <Form label={t("library.catalogue.details")} error={save.error} onSubmit={(v) => void save.run(v)}>
      {FIELDS.map((f) => (
        <TextField key={f} name={f} label={t(`library.fields.${f}`)} defaultValue={title?.[f] ?? ""} isRequired={f !== "isbn" && f !== "publisher"} maxLength={200} />
      ))}
      <Button type="submit" kind="primary" isPending={save.pending}>
        {t("common.save")}
      </Button>
    </Form>
  );
}

function One({ place, id, manage, onClose }: { place: Place; id: string; manage: boolean; onClose: () => void }) {
  const { t } = useTranslation();
  const path = { title_id: id };
  const [labels, setLabels] = useState(false);
  const found = useLibrary(["title", id], () => send(api.GET("/library/titles/{title_id}", { params: { path } })));
  const add = useAction(
    (v: Record<string, string>) => {
      const numbers = (v.numbers ?? "").split(/[\s,]+/).filter(Boolean);
      return send(
        api.POST("/library/titles/{title_id}/copies", {
          params: { path },
          body: { campus_id: place.campusId, numbers, count: numbers.length ? null : Number(v.count || 1), price: v.price ? toPaise(v.price) : null },
        }),
      );
    },
    { refresh: [LIBRARY], success: t("library.saved") },
  );
  const change = useAction(
    (copy: { id: string; version: number }, action: "withdraw" | "restore" | "found", reason: string) =>
      send(api.PUT("/library/copies/{copy_id}", { params: { path: { copy_id: copy.id } }, body: { action, reason, version: copy.version } })),
    { refresh: [LIBRARY], success: t("library.saved") },
  );
  const [reason, setReason] = useState("");
  return (
    <>
      <div className="no-print">
        <Button onPress={onClose}>{t("library.catalogue.back")}</Button>
      </div>
      <Loaded query={found}>
        {({ title, items }) => (
          <>
            <div className="no-print">
              <h2>{title.name}</h2>
              <p>{[title.authors, title.subject, title.language, title.isbn].filter(Boolean).join(", ")}</p>
              {manage && <TitleForm key={title.version} schoolId={place.schoolId} title={title} onDone={() => undefined} />}
              <Section title={t("library.catalogue.copies")}>
                {manage && <TextField label={t("library.catalogue.reason")} hint={t("library.catalogue.reasonHint")} value={reason} onChange={setReason} />}
                {change.error && <Notice kind="error">{change.error.message}</Notice>}
                <ul className="plain">
                  {items.map((c) => {
                    const action = c.state === "lost" ? "found" : c.state === "withdrawn" || c.state === "damaged" ? "restore" : c.state === "available" ? "withdraw" : null;
                    return (
                      <li key={c.id}>
                        <strong>{c.number}</strong> <span>{t(`library.copies.${c.state}`)}</span> {c.reason && <span>{c.reason}</span>}
                        {manage && action && (
                          <span className="actions">
                            <Button isDisabled={reason.trim().length < 3} onPress={() => void change.run(c, action, reason)}>
                              {t(`library.catalogue.${action}`, { number: c.number })}
                            </Button>
                          </span>
                        )}
                      </li>
                    );
                  })}
                </ul>
                {manage && (
                  <Form label={t("library.catalogue.addCopies")} error={add.error} onSubmit={(v) => void add.run(v)}>
                    <TextField name="numbers" label={t("library.catalogue.numbers")} hint={t("library.catalogue.numbersHint")} />
                    <TextField name="count" type="number" label={t("library.catalogue.count")} />
                    <TextField name="price" label={t("library.catalogue.price")} />
                    <Button type="submit" isPending={add.pending}>
                      {t("library.catalogue.addCopies")}
                    </Button>
                  </Form>
                )}
              </Section>
              {manage && <Button onPress={() => setLabels(!labels)}>{t("library.catalogue.labels")}</Button>}
            </div>
            {labels && (
              <>
                <div className="labels">
                  {items
                    .filter((c) => c.state !== "withdrawn")
                    .map((c) => (
                      <figure key={c.id} className="label">
                        <figcaption>{title.name}</figcaption>
                        <Barcode text={c.number} />
                        <span>{c.number}</span>
                      </figure>
                    ))}
                </div>
                <div className="no-print">
                  <Button onPress={() => window.print()}>{t("library.catalogue.print")}</Button>
                </div>
              </>
            )}
          </>
        )}
      </Loaded>
    </>
  );
}

function Import({ place }: { place: Place }) {
  const { t } = useTranslation();
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<LibraryImportResult | null>(null);
  const run = useAction(
    async (save: boolean) => {
      if (!file) throw new Error();
      return send(
        api.POST("/library/campuses/{campus_id}/imports", {
          params: { path: { campus_id: place.campusId } },
          body: { file_name: file.name, file_base64: await asBase64(file), save },
        }),
      );
    },
    { refresh: [LIBRARY], onDone: setResult },
  );
  return (
    <Section title={t("library.import.title")}>
      <p className="hint">{t("library.import.hint")}</p>
      <label>
        {t("library.import.file")}
        <input type="file" accept=".xlsx" onChange={(e) => (setFile(e.target.files?.[0] ?? null), setResult(null))} />
      </label>
      <Button isDisabled={!file} isPending={run.pending} onPress={() => void run.run(false)}>
        {t("library.import.check")}
      </Button>
      {run.error && <Notice kind="error">{run.error.fields.file ? t("library.import.refused") : run.error.message}</Notice>}
      {result && (
        <>
          <Notice kind={result.faults.length ? "error" : "success"}>
            {result.saved
              ? t("library.import.saved", { titles: result.titles, copies: result.copies })
              : result.faults.length
                ? t("library.import.faults", { count: result.faults.length })
                : t("library.import.ready", { titles: result.titles, copies: result.copies })}
          </Notice>
          <ul className="plain">
            {result.faults.map((f) => (
              <li key={`${f.row}-${f.column}-${f.code}`}>{t("library.import.fault", { row: f.row, column: f.column, problem: t(`library.faults.${f.code}`) })}</li>
            ))}
          </ul>
          {!result.saved && !result.faults.length && (
            <Button kind="primary" isPending={run.pending} onPress={() => void run.run(true)}>
              {t("library.import.save")}
            </Button>
          )}
        </>
      )}
    </Section>
  );
}
