import { useTranslation } from "react-i18next";

import { type News, type Preference, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, CheckField, EmptyState, Notice, Section, usePages } from "../../components";
import { COMM, useCommData } from "./data";

type Who = "family" | "me";

/** What the school told the signed-in person: a guardian or a staff member. */
export function NewsList({ who }: { who: Who }) {
  const { t } = useTranslation();
  const pages = usePages<News>([COMM, "news", who], (cursor) =>
    send(api.GET(who === "me" ? "/me/circulars" : "/family/circulars", { params: { query: { cursor } } })),
  );
  const items = pages.data?.pages.flatMap((p) => p.items) ?? [];
  if (pages.isPending) return null;
  return (
    <>
      {!items.length && <EmptyState>{t("comm.news.none")}</EmptyState>}
      <ul className="plain">
        {items.map((item) => (
          <Item key={item.id} who={who} item={item} />
        ))}
      </ul>
      {pages.hasNextPage && (
        <Button isPending={pages.isFetchingNextPage} onPress={() => void pages.fetchNextPage()}>
          {t("common.showMore")}
        </Button>
      )}
    </>
  );
}

function Item({ who, item }: { who: Who; item: News }) {
  const { t } = useTranslation();
  const dates = useDates();
  const path = { circular_id: item.id };
  const see = useAction(
    () =>
      send(
        api.POST(who === "me" ? "/me/circulars/{circular_id}/seen" : "/family/circulars/{circular_id}/seen", {
          params: { path },
        }),
      ),
    { refresh: [COMM] },
  );
  const answer = useAction(
    (yes: boolean) =>
      send(
        api.POST(who === "me" ? "/me/circulars/{circular_id}/answer" : "/family/circulars/{circular_id}/answer", {
          params: { path },
          body: { answer: yes },
        }),
      ),
    { refresh: [COMM], success: t("comm.news.answered") },
  );
  return (
    <li className="work">
      <article>
        <h2>{item.kind === "alert" ? t("comm.news.alert", { title: item.title }) : item.title}</h2>
        <p className="hint">
          {[item.from_school, dates.long(item.at), !item.seen && t("comm.news.new")].filter(Boolean).join(", ")}
        </p>
        <p className="prose">{item.body}</p>
        {item.has_file && (
          <p>
            <a href={`/api/v1/${who}/circulars/${item.id}/file`} download>
              {t("comm.news.file", { title: item.title })}
            </a>
          </p>
        )}
        {answer.error && <Notice kind="error">{answer.error.message}</Notice>}
        <div className="actions">
          {item.answer_wanted && (
            <>
              <Button aria-pressed={item.answer === true} onPress={() => void answer.run(true)}>
                {t("comm.news.yes", { title: item.title })}
              </Button>
              <Button aria-pressed={item.answer === false} onPress={() => void answer.run(false)}>
                {t("comm.news.no", { title: item.title })}
              </Button>
            </>
          )}
          {!item.seen && (
            <Button kind="quiet" onPress={() => void see.run()}>
              {t("comm.news.seen", { title: item.title })}
            </Button>
          )}
        </div>
      </article>
    </li>
  );
}

const WAYS = ["email", "sms", "whatsapp"] as const;

/** Which ways a person wants to be reached by (FR-014). */
export function Receiving({ who }: { who: Who }) {
  const { t } = useTranslation();
  const url = who === "me" ? "/me/preferences" : "/family/preferences";
  const found = useCommData(["preferences", who], () => send(api.GET(url)));
  const save = useAction(
    (body: Preference) => send(api.PUT(url, { body })),
    { refresh: [COMM], success: t("comm.receiving.saved") },
  );
  if (!found.data) return null;
  return (
    <Section title={t("comm.receiving.title")}>
      <p className="hint">{t("comm.receiving.hint")}</p>
      {save.error && <Notice kind="error">{save.error.message}</Notice>}
      {WAYS.map((way) => (
        <CheckField
          key={way}
          label={t(`comm.ways.${way}`)}
          isSelected={found.data.items.find((i) => i.way === way)?.allowed ?? false}
          onChange={(allowed) => void save.run({ way, allowed })}
        />
      ))}
    </Section>
  );
}
