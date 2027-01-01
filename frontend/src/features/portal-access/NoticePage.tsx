import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type PortalNotice, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, ChangedNotice, EmptyState, Form, LinkButton, Loading, Notice, Page } from "../../components";
import { Loaded, useSeenVersion } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { PORTAL, usePortal } from "./data";
import { LongText } from "./LongText";

/** The privacy notice that guardians see before anything else. The school writes it. */
export function NoticePage() {
  const { t } = useTranslation();
  const found = useStudentSchools("portal.view");
  const id = found.school?.id ?? "";
  const query = usePortal(
    ["notice", id],
    () => send(api.GET("/schools/{school_id}/portal-notice", { params: { path: { school_id: id } } })),
    id !== "",
  );
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page title={t("portalAccess.notice.title")} actions={<LinkButton to="/students">{t("students.back")}</LinkButton>}>
      <SchoolChoice found={found} />
      <Loaded query={query}>{(now) => <Text key={now.school_id} now={now} />}</Loaded>
    </Page>
  );
}

function Text({ now }: { now: PortalNotice }) {
  const { t } = useTranslation();
  const dates = useDates();
  const { can } = usePermissions();
  const [text, setText] = useState(now.text);
  const save = useAction(
    (number: number) =>
      send(
        api.PUT("/schools/{school_id}/portal-notice", {
          params: { path: { school_id: now.school_id } },
          body: { number, text },
        }),
      ),
    { refresh: [PORTAL], success: t("portalAccess.notice.saved") },
  );
  const number = useSeenVersion(now.number, save.error);
  const written = now.written_at && <p className="hint">{t("portalAccess.notice.written", { number: now.number, date: dates.long(now.written_at) })}</p>;
  if (!can("portal.manage", now.school_id)) {
    return now.number ? (
      <>
        {written}
        <p className="prose">{now.text}</p>
      </>
    ) : (
      <EmptyState>{t("portalAccess.notice.none")}</EmptyState>
    );
  }
  return (
    <>
      <Notice>{t("portalAccess.notice.advice")}</Notice>
      {written}
      <ChangedNotice error={save.error} refresh={PORTAL} items={[[t("portalAccess.notice.text"), now.text]]} />
      <Form error={save.error} onSubmit={() => void save.run(number)}>
        <LongText label={t("portalAccess.notice.text")} hint={t("portalAccess.notice.hint")} name="text" value={text} onChange={setText} minLength={20} maxLength={20000} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("portalAccess.notice.save")}
          </Button>
        </div>
      </Form>
    </>
  );
}
