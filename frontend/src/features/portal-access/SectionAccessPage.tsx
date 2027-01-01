import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";

import { type AcademicYear, api, type PortalAccess, type SchoolSection, type SectionAccessResult, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, CheckField, Dialog, EmptyState, Form, LinkButton, Notice, Page, SelectField, Status } from "../../components";
import { Loaded, useYear } from "../academics/data";
import { useSection, useSectionName } from "../students/data";
import { PORTAL, useLetters, usePortal, waitingFor } from "./data";
import { Letters } from "./Letters";

const STATES = ["active", "waiting", "no_access", "withdrawn", "ended"] as const;

/** Who in a class uses the portal, giving access to the whole class, and letters for those who wait. */
export function SectionAccessPage() {
  const { id = "" } = useParams();
  return (
    <Loaded query={useSection(id)}>
      {(section) => <InYear section={section} />}
    </Loaded>
  );
}

function InYear({ section }: { section: SchoolSection }) {
  return <Loaded query={useYear(section.year_id)}>{(year) => <Access section={section} year={year} />}</Loaded>;
}

function Access({ section, year }: { section: SchoolSection; year: AcademicYear }) {
  const { t } = useTranslation();
  const dates = useDates();
  const name = useSectionName()({ class_name: section.class_name, section_name: section.name });
  const { can } = usePermissions();
  const [giving, setGiving] = useState(false);
  const [only, setOnly] = useState("");
  const { letters, make, close } = useLetters(year.school_id);
  const manages = can("portal.manage", year.school_id, section.campus_id);
  const query = usePortal(["section", section.id], () =>
    send(api.GET("/sections/{section_id}/portal-access", { params: { path: { section_id: section.id } } })),
  );
  if (letters) return <Letters letters={letters} onClose={close} />;
  const count = (rows: PortalAccess[], state: string) => rows.filter((r) => r.state === state).length;
  return (
    <Page
      title={t("portalAccess.ofSection", { section: name })}
      actions={<LinkButton to={`/students/sections/${section.id}`}>{t("portalAccess.toSection")}</LinkButton>}
    >
      {make.error && <Notice kind="error">{make.error.message || t("errors.server")}</Notice>}
      <Loaded query={query}>
        {(rows) => {
          const waiting = waitingFor(rows);
          return (
            <>
              <p role="status">{t("portalAccess.counts", { active: count(rows, "active"), waiting: count(rows, "waiting"), none: count(rows, "no_access") })}</p>
              {manages && (
                <div className="actions">
                  <Button kind="primary" onPress={() => setGiving(true)}>
                    {t("portalAccess.giveSection")}
                  </Button>
                  {waiting.length > 0 && (
                    <Button isPending={make.pending} onPress={() => void make.run(waiting)}>
                      {t("portalAccess.letter.makeMany", { count: waiting.length })}
                    </Button>
                  )}
                </div>
              )}
              <div className="filters">
                <SelectField
                  label={t("portalAccess.show")}
                  value={only}
                  onChange={(e) => setOnly(e.target.value)}
                  options={[{ value: "", label: t("common.any") }, ...STATES.map((s) => ({ value: s, label: t(`status.${s}`) }))]}
                />
              </div>
              {!rows.length && <EmptyState>{t("portalAccess.noGuardians")}</EmptyState>}
              <ul className="plain">
                {rows
                  .filter((r) => !only || r.state === only)
                  .map((r) => (
                    <li key={`${r.student_id} ${r.guardian_id}`}>
                      <div>
                        <Link to={`/students/${r.student_id}/portal`}>{r.student_name}</Link>
                        <span className="hint">
                          {[r.guardian_name, r.last_sign_in && t("portalAccess.lastSignIn", { date: dates.long(r.last_sign_in) }), r.phone_missing && t("portalAccess.noPhone")]
                            .filter(Boolean)
                            .join(", ")}
                        </span>
                      </div>
                      <Status value={r.state} />
                    </li>
                  ))}
              </ul>
            </>
          );
        }}
      </Loaded>
      {giving && <GiveAll section={section} onClose={() => setGiving(false)} />}
    </Page>
  );
}

/** First shows who would get access and who is left out, and saves only after that. */
function GiveAll({ section, onClose }: { section: SchoolSection; onClose: () => void }) {
  const { t } = useTranslation();
  const [found, setFound] = useState<SectionAccessResult | null>(null);
  const [fees, setFees] = useState(true);
  const give = (preview: boolean) =>
    send(
      api.POST("/sections/{section_id}/portal-access", {
        params: { path: { section_id: section.id } },
        body: { fees, preview },
      }),
    );
  const look = useAction(() => give(true), { onDone: setFound });
  const save = useAction(() => give(false), { refresh: [PORTAL], success: t("portalAccess.saved"), onDone: onClose });
  return (
    <Dialog title={t("portalAccess.giveSection")} onClose={onClose}>
      <Form error={save.error ?? look.error} onSubmit={() => void (found ? save.run() : look.run())}>
        {found ? (
          <>
            <p>
              <strong>{t("portalAccess.willGet", { count: found.given.length })}</strong>
            </p>
            {found.left_out.length > 0 && (
              <>
                <p>{t("portalAccess.leftOut")}</p>
                <ul className="plain">
                  {found.left_out.map((x) => (
                    <li key={x.student_id}>
                      <span>{x.student_name}</span>
                      <span className="hint">{t(`portalAccess.reasons.${x.reason}`)}</span>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </>
        ) : (
          <>
            <p>{t("portalAccess.sectionText")}</p>
            <CheckField label={t("portalAccess.feesToo")} hint={t("portalAccess.feesHint")} isSelected={fees} onChange={setFees} />
          </>
        )}
        {look.error?.code === "notice_missing" && <LinkButton to="/students/portal-notice">{t("portalAccess.notice.title")}</LinkButton>}
        <div className="actions">
          {(!found || found.given.length > 0) && (
            <Button type="submit" kind="primary" isPending={look.pending || save.pending}>
              {t(found ? "portalAccess.give" : "common.continue")}
            </Button>
          )}
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
