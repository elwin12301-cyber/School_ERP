import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type LibraryScanned, type LibraryStockCheck, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, EmptyState, Form, Notice, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { LIBRARY, LibraryPlace, type Place, useLibrary } from "./data";

/** The yearly check of the shelves (story 5). */
export function StockPage() {
  const { canAnywhere } = usePermissions();
  return (
    <LibraryPlace title="library.stock.title" code={canAnywhere("library.manage") ? "library.manage" : "library.approve"}>
      {(place) => <Checks place={place} />}
    </LibraryPlace>
  );
}

function Checks({ place }: { place: Place }) {
  const { t } = useTranslation();
  const { canAnywhere } = usePermissions();
  const path = { campus_id: place.campusId };
  const found = useLibrary(["checks", place.campusId], () => send(api.GET("/library/campuses/{campus_id}/stock-checks", { params: { path } })));
  const start = useAction(() => send(api.POST("/library/campuses/{campus_id}/stock-checks", { params: { path } })), { refresh: [LIBRARY] });
  return (
    <Loaded query={found}>
      {(list) => (
        <>
          {canAnywhere("library.manage") && !list.items.some((c) => !c.closed) && (
            <Button kind="primary" isPending={start.pending} onPress={() => void start.run()}>
              {t("library.stock.start")}
            </Button>
          )}
          {start.error && <Notice kind="error">{start.error.message}</Notice>}
          {list.items.length ? (
            list.items.map((check) => <One key={check.id} check={check} />)
          ) : (
            <EmptyState>{t("library.stock.none")}</EmptyState>
          )}
        </>
      )}
    </Loaded>
  );
}

function One({ check }: { check: LibraryStockCheck }) {
  const { t } = useTranslation();
  const dates = useDates();
  const { canAnywhere } = usePermissions();
  const path = { check_id: check.id };
  const [number, setNumber] = useState("");
  const [last, setLast] = useState<LibraryScanned | null>(null);
  const scan = useAction(() => send(api.POST("/library/stock-checks/{check_id}/scans", { params: { path }, body: { number } })), {
    refresh: [LIBRARY],
    onDone: (r) => (setLast(r), setNumber("")),
  });
  const close = useAction(
    () => send(api.POST("/library/stock-checks/{check_id}/actions", { params: { path }, body: { action: "close", version: check.version } })),
    { refresh: [LIBRARY] },
  );
  const decide = useAction(
    (approve: boolean) => send(api.POST("/library/stock-checks/{check_id}/write-off", { params: { path }, body: { approve, version: check.version } })),
    { refresh: [LIBRARY], success: t("library.saved") },
  );
  return (
    <section>
      <h2>{t("library.stock.of", { date: dates.date(check.started_on) })}</h2>
      {!check.closed && canAnywhere("library.manage") && (
        <>
          <p>{t("library.stock.seen", { count: check.seen })}</p>
          <Form label={t("library.stock.scan")} error={scan.error} onSubmit={() => void scan.run()}>
            <TextField label={t("library.number")} value={number} onChange={setNumber} isRequired />
            <Button type="submit" isPending={scan.pending}>
              {t("library.stock.scan")}
            </Button>
          </Form>
          {last && (
            <Notice>
              {t("library.stock.scanned", { number: last.number, title: last.title })} {last.note && t(`library.notes.${last.note}`)}
            </Notice>
          )}
          <Button isPending={close.pending} onPress={() => void close.run()}>
            {t("library.stock.close")}
          </Button>
        </>
      )}
      {check.closed && (
        <>
          <p>{t("library.stock.result", { count: check.missing.length, expected: check.expected })}</p>
          <ul className="lines">
            {check.missing.map((c) => (
              <li key={c.id}>
                <strong>{c.number}</strong> <span>{t(`library.copies.${c.state}`)}</span>
              </li>
            ))}
          </ul>
          {check.approved && <Notice kind="success">{t("library.stock.writtenOff")}</Notice>}
          {!check.approved && check.missing.length > 0 && canAnywhere("library.approve") && (
            <div className="actions">
              <Button onPress={() => void decide.run(true)}>{t("library.stock.approve")}</Button>
              <Button onPress={() => void decide.run(false)}>{t("library.stock.refuse")}</Button>
            </div>
          )}
          {decide.error && <Notice kind="error">{decide.error.message}</Notice>}
        </>
      )}
    </section>
  );
}
