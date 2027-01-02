import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type Conversation, type Overseen, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, Form, Loading, Notice, Page, Section, SelectField, Table, TextField, usePages } from "../../components";
import { Loaded } from "../academics/data";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { COMM, useCommData } from "./data";
import { Messages, ThreadList, Write } from "./Talk";

/** Teachers write with guardians; leaders may open a conversation with a reason (story 4). */
export function MessagesPage() {
  const { t } = useTranslation();
  const { canAnywhere } = usePermissions();
  return (
    <Page title={t("comm.talk.title")}>
      {canAnywhere("message.converse") && <Mine />}
      {canAnywhere("message.oversee") && <Oversight />}
    </Page>
  );
}

function Mine() {
  const { t } = useTranslation();
  const [open, setOpen] = useState<string | null>(null);
  const threads = useCommData(["my-threads"], () => send(api.GET("/me/threads")));
  if (open) {
    return (
      <>
        <div>
          <Button onPress={() => setOpen(null)}>{t("comm.talk.back")}</Button>
        </div>
        <Thread id={open} />
      </>
    );
  }
  return (
    <>
      <Loaded query={threads}>{(found) => <ThreadList items={found.items} open={setOpen} />}</Loaded>
      <Start onStarted={setOpen} />
    </>
  );
}

function Thread({ id }: { id: string }) {
  const { t } = useTranslation();
  const path = { thread_id: id };
  const query = useCommData(["my-thread", id], () => send(api.GET("/me/threads/{thread_id}", { params: { path } })));
  return (
    <Loaded query={query}>
      {(found) => (
        <Section title={t("comm.talk.with", { name: found.thread.with_name, child: found.thread.student_name })}>
          <Messages found={found} />
          <Write
            label={t("comm.talk.reply")}
            onSend={(body) => send(api.POST("/me/threads/{thread_id}/messages", { params: { path }, body: { body } }))}
          />
        </Section>
      )}
    </Loaded>
  );
}

function Start({ onStarted }: { onStarted: (id: string) => void }) {
  const { t } = useTranslation();
  const [chosen, setChosen] = useState("");
  const contacts = useCommData(["contacts"], () => send(api.GET("/me/thread-contacts")));
  const items = (contacts.data?.items ?? []).map((c) => ({
    ...c,
    key: `${c.guardian_id}/${c.student_id}`,
  }));
  const found = items.find((i) => i.key === chosen) ?? items[0];
  if (!found) return null;
  return (
    <Section title={t("comm.talk.new")}>
      <SelectField
        label={t("comm.talk.guardian")}
        value={found.key}
        onChange={(e) => setChosen(e.target.value)}
        options={items.map((i) => ({
          value: i.key,
          label: t("comm.talk.with", { name: i.guardian_name, child: i.student_name }),
        }))}
      />
      <Write
        label={t("comm.talk.message")}
        onSend={async (body) => {
          const made = await send(
            api.POST("/me/threads", {
              body: { guardian_id: found.guardian_id, student_id: found.student_id, body },
            }),
          );
          onStarted(made.thread.id);
        }}
      />
    </Section>
  );
}

function Oversight() {
  const found = useStudentSchools("message.oversee");
  if (found.query.isPending) return <Loading />;
  if (!found.school) return null;
  return (
    <>
      <SchoolChoice found={found} />
      <School key={found.school.id} schoolId={found.school.id} />
    </>
  );
}

function School({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const dates = useDates();
  const [asked, setAsked] = useState<Overseen | null>(null);
  const [shown, setShown] = useState<Conversation | null>(null);
  const pages = usePages<Overseen>([COMM, "overseen", schoolId], (cursor) =>
    send(api.GET("/comm/schools/{school_id}/threads", { params: { path: { school_id: schoolId }, query: { cursor } } })),
  );
  const open = useAction(
    (reason: string) =>
      send(
        api.POST("/comm/threads/{thread_id}/open", {
          params: { path: { thread_id: asked?.id ?? "" } },
          body: { reason },
        }),
      ),
    {
      onDone: (conversation) => {
        setShown(conversation);
        setAsked(null);
      },
    },
  );
  return (
    <Section title={t("comm.talk.oversight")}>
      <p className="hint">{t("comm.talk.oversightHint")}</p>
      <Table
        label={t("comm.talk.oversight")}
        pages={pages}
        rowKey={(r) => r.id}
        empty={t("comm.talk.none")}
        columns={[
          { title: t("comm.talk.child"), cell: (r) => r.student_name },
          { title: t("comm.talk.between"), cell: (r) => `${r.guardian_name}, ${r.teacher_name}` },
          { title: t("comm.talk.last"), cell: (r) => `${dates.long(r.last_at)} (${r.messages})` },
          {
            title: t("comm.talk.action"),
            cell: (r) => (
              <Button
                aria-label={t("comm.talk.openWith", { name: r.teacher_name, child: r.student_name })}
                onPress={() => {
                  setAsked(r);
                  setShown(null);
                }}
              >
                {t("comm.talk.open")}
              </Button>
            ),
          },
        ]}
      />
      {asked && (
        <Form label={t("comm.talk.whyOpen")} error={open.error} onSubmit={({ reason = "" }) => void open.run(reason)}>
          <Notice>{t("comm.talk.whyNotice")}</Notice>
          <TextField name="reason" label={t("common.reason")} isRequired minLength={3} maxLength={500} />
          <div className="actions">
            <Button type="submit" kind="primary" isPending={open.pending}>
              {t("comm.talk.open")}
            </Button>
            <Button onPress={() => setAsked(null)}>{t("common.cancel")}</Button>
          </div>
        </Form>
      )}
      {shown && <Messages found={shown} />}
    </Section>
  );
}
