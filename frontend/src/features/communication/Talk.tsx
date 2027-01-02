import { useState } from "react";
import { useTranslation } from "react-i18next";

import type { Conversation, MessageThread } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, EmptyState, Form } from "../../components";
import { COMM, TextArea } from "./data";

/** The conversations of a person, newest first. */
export function ThreadList({ items, open }: { items: MessageThread[]; open: (id: string) => void }) {
  const { t } = useTranslation();
  const dates = useDates();
  if (!items.length) return <EmptyState>{t("comm.talk.none")}</EmptyState>;
  return (
    <ul className="plain">
      {items.map((item) => (
        <li key={item.id}>
          <span>
            {t("comm.talk.with", { name: item.with_name, child: item.student_name })}
            <span className="hint">
              {[dates.long(item.last_at), item.unread > 0 && t("comm.talk.unread", { count: item.unread })]
                .filter(Boolean)
                .join(", ")}
            </span>
          </span>
          <Button
            aria-label={t("comm.talk.openWith", { name: item.with_name, child: item.student_name })}
            onPress={() => open(item.id)}
          >
            {t("comm.talk.open")}
          </Button>
        </li>
      ))}
    </ul>
  );
}

export function Messages({ found }: { found: Conversation }) {
  const dates = useDates();
  const { t } = useTranslation();
  return (
    <ul className="plain" aria-label={t("comm.talk.messages")}>
      {found.messages.map((m) => (
        <li key={m.id} className="work">
          <span className="prose">{m.body}</span>
          <span className="hint">
            {[m.mine ? t("comm.talk.you") : m.from_name, dates.long(m.at), m.mine && m.seen && t("comm.talk.seen")]
              .filter(Boolean)
              .join(", ")}
          </span>
        </li>
      ))}
    </ul>
  );
}

/** Messages cannot be changed once sent, so the button says "Send". */
export function Write({ label, onSend }: { label: string; onSend: (body: string) => Promise<unknown> }) {
  const { t } = useTranslation();
  const [body, setBody] = useState("");
  const save = useAction(
    async () => {
      await onSend(body);
      setBody("");
    },
    { refresh: [COMM], success: t("comm.talk.sent") },
  );
  return (
    <Form label={label} error={save.error} onSubmit={() => void save.run()}>
      <TextArea label={label} value={body} onChange={setBody} max={2000} rows={3} />
      <div className="actions">
        <Button type="submit" kind="primary" isPending={save.pending}>
          {t("comm.talk.send")}
        </Button>
      </div>
    </Form>
  );
}
