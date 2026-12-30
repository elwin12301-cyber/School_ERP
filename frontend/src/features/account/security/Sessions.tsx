import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { api, send } from "../../../api/client";
import { useAction, useErrorText } from "../../../app/actions";
import { useDates } from "../../../app/dates";
import { useRestartSession } from "../../../app/session";
import { Button, Loading, Notice, Section } from "../../../components";

export function Sessions() {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const dates = useDates();
  const restart = useRestartSession();
  const sessions = useQuery({ queryKey: ["sessions"], queryFn: () => send(api.GET("/me/sessions")) });
  const end = useAction(
    (session_id: string) =>
      send(api.DELETE("/me/sessions/{session_id}", { params: { path: { session_id } } })),
    { refresh: ["sessions"], success: t("sessions.ended") },
  );
  const endAll = useAction(() => send(api.DELETE("/me/sessions")), { onDone: () => void restart() });
  const error = end.error ?? endAll.error ?? sessions.error;
  return (
    <Section title={t("sessions.title")}>
      <p>{t("sessions.text")}</p>
      {error && <Notice kind="error">{errorText(error)}</Notice>}
      {sessions.isPending && <Loading />}
      <ul className="plain">
        {sessions.data?.map((s) => (
          <li key={s.id}>
            <span>
              <strong>{s.device_label}</strong>{" "}
              {s.current && <span className="muted">{t("sessions.current")}</span>}
              <span className="hint">
                {t("sessions.seen", { when: dates.long(s.last_seen_at), address: s.ip_address })}
              </span>
            </span>
            {!s.current && (
              <Button
                aria-label={t("sessions.endOne", { device: s.device_label })}
                isPending={end.pending}
                onPress={() => void end.run(s.id)}
              >
                {t("sessions.end")}
              </Button>
            )}
          </li>
        ))}
      </ul>
      <div>
        <Button isPending={endAll.pending} onPress={() => void endAll.run()}>
          {t("sessions.endAll")}
        </Button>
      </div>
    </Section>
  );
}
