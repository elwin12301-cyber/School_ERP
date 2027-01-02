import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type FamilyChild, api, send } from "../../api/client";
import { Button, Page, Section, SelectField } from "../../components";
import { Loaded } from "../academics/data";
import { ChildPage, WithChild } from "../family/data";
import { useCommData } from "./data";
import { NewsList, Receiving } from "./NewsList";
import { Messages, ThreadList, Write } from "./Talk";

/** Everything the schools told this family. */
export function FamilyNewsPage() {
  const { t } = useTranslation();
  return (
    <Page title={t("comm.news.title")}>
      <NewsList who="family" />
      <Receiving who="family" />
    </Page>
  );
}

/** Writing with the teachers of one child (story 4). */
export function FamilyMessagesPage() {
  return <WithChild>{(child) => <Talking key={child.student_id} child={child} />}</WithChild>;
}

function Talking({ child }: { child: FamilyChild }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState<string | null>(null);
  const path = { student_id: child.student_id };
  const threads = useCommData(["threads", child.student_id], () =>
    send(api.GET("/family/children/{student_id}/threads", { params: { path } })),
  );
  return (
    <ChildPage child={child} title={t("family.messages.title")}>
      {open ? (
        <>
          <div>
            <Button onPress={() => setOpen(null)}>{t("comm.talk.back")}</Button>
          </div>
          <Thread id={open} />
        </>
      ) : (
        <>
          <Loaded query={threads}>{(found) => <ThreadList items={found.items} open={setOpen} />}</Loaded>
          <Start child={child} onStarted={setOpen} />
        </>
      )}
    </ChildPage>
  );
}

function Thread({ id }: { id: string }) {
  const { t } = useTranslation();
  const path = { thread_id: id };
  const query = useCommData(["thread", id], () => send(api.GET("/family/threads/{thread_id}", { params: { path } })));
  return (
    <Loaded query={query}>
      {(found) => (
        <Section title={t("comm.talk.with", { name: found.thread.with_name, child: found.thread.student_name })}>
          <Messages found={found} />
          {found.may_write && (
            <Write
              label={t("comm.talk.reply")}
              onSend={(body) => send(api.POST("/family/threads/{thread_id}/messages", { params: { path }, body: { body } }))}
            />
          )}
        </Section>
      )}
    </Loaded>
  );
}

function Start({ child, onStarted }: { child: FamilyChild; onStarted: (id: string) => void }) {
  const { t } = useTranslation();
  const [teacher, setTeacher] = useState("");
  const path = { student_id: child.student_id };
  const teachers = useCommData(["teachers", child.student_id], () =>
    send(api.GET("/family/children/{student_id}/teachers", { params: { path } })),
  );
  const items = teachers.data?.items ?? [];
  const chosen = teacher || items[0]?.user_id;
  if (!chosen) return null;
  return (
    <Section title={t("comm.talk.new")}>
      <SelectField
        label={t("comm.talk.teacher")}
        value={chosen}
        onChange={(e) => setTeacher(e.target.value)}
        options={items.map((i) => ({ value: i.user_id, label: t("comm.talk.teaches", { name: i.name, what: i.teaches }) }))}
      />
      <Write
        label={t("comm.talk.message")}
        onSend={async (body) => {
          const made = await send(
            api.POST("/family/children/{student_id}/threads", {
              params: { path },
              body: { teacher_id: chosen, body },
            }),
          );
          onStarted(made.thread.id);
        }}
      />
    </Section>
  );
}
