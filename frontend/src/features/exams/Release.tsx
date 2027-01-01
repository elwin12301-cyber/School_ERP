import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type ResultRelease, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, Dialog, Form, TextField } from "../../components";
import { useSeenVersion } from "../academics/data";
import { EXAMS, useExamData } from "./data";

/** What a date and time field holds, in the person's own time zone. */
const local = (value: string) => new Date(value).toLocaleString("sv-SE").slice(0, 16).replace(" ", "T");

/** A time typed in such a field, as the API reads it. Null if it is empty. */
export const moment = (text: string | undefined) => (text ? new Date(text).toISOString() : null);

/** From when families see published results, as long as that time is ahead. */
export function Release({ publicationId, changes }: { publicationId: string; changes: boolean }) {
  const { t } = useTranslation();
  const dates = useDates();
  const [changing, setChanging] = useState(false);
  const query = useExamData(["release", publicationId], () =>
    send(api.GET("/publications/{publication_id}/release", { params: { path: { publication_id: publicationId } } })),
  );
  const at = query.data?.release_at;
  if (!query.data || !at || new Date(at) <= new Date()) return null;
  return (
    <span className="hint">
      {t("exams.release.from", { date: dates.long(at) })}{" "}
      {changes && (
        <Button kind="quiet" onPress={() => setChanging(true)}>
          {t("exams.release.change")}
        </Button>
      )}
      {changing && <Change now={query.data} at={at} onClose={() => setChanging(false)} />}
    </span>
  );
}

function Change({ now, at, onClose }: { now: ResultRelease; at: string; onClose: () => void }) {
  const { t } = useTranslation();
  const save = useAction(
    (release_at: string | null, version: number) =>
      send(
        api.PUT("/publications/{publication_id}/release", {
          params: { path: { publication_id: now.publication_id } },
          body: { version, release_at },
        }),
      ),
    { refresh: [EXAMS], success: t("exams.release.saved"), onDone: onClose },
  );
  const version = useSeenVersion(now.version, save.error);
  return (
    <Dialog title={t("exams.release.title")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(moment(v.release_at), version)}>
        <TextField name="release_at" type="datetime-local" label={t("exams.release.at")} defaultValue={local(at)} isRequired />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("exams.release.save")}
          </Button>
          <Button isPending={save.pending} onPress={() => void save.run(null, version)}>
            {t("exams.release.now")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
