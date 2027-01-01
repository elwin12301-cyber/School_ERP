import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import { api, type PortalAccess, send, type Student } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, CheckField, ConfirmDialog, Dialog, EmptyState, Form, LinkButton, Notice, Page, Status } from "../../components";
import { Loaded } from "../academics/data";
import { useSchools } from "../schools/useSchools";
import { useStudent } from "../students/data";
import { PORTAL, useLetters, usePortal } from "./data";
import { Letters } from "./Letters";

/** Which guardians of one student can use the portal, and changing it. */
export function StudentAccessPage() {
  const { id = "" } = useParams();
  return <Loaded query={useStudent(id)}>{(student) => <Access student={student} />}</Loaded>;
}

type Asking = { kind: "give" | "fees" | "end"; row: PortalAccess } | null;

function Access({ student }: { student: Student }) {
  const { t } = useTranslation();
  const dates = useDates();
  const { can } = usePermissions();
  const [asking, setAsking] = useState<Asking>(null);
  const campus = student.place?.campus_id ?? student.admissions.find((a) => a.status !== "former")?.campus_id ?? undefined;
  const school = useSchools().data?.find((s) => s.campuses.some((c) => c.id === campus))?.id ?? "";
  const { letters, make, close } = useLetters(school);
  const manages = can("portal.manage", school, campus) && !student.earlier_only;
  const query = usePortal(["student", student.id], () =>
    send(api.GET("/students/{student_id}/portal-access", { params: { path: { student_id: student.id } } })),
  );
  if (letters) return <Letters letters={letters} onClose={close} />;
  return (
    <Page
      title={t("portalAccess.ofStudent", { name: student.full_name })}
      actions={<LinkButton to={`/students/${student.id}`}>{t("exams.cards.toStudent")}</LinkButton>}
    >
      <p>{t("portalAccess.about")}</p>
      {make.error && <Notice kind="error">{make.error.message || t("errors.server")}</Notice>}
      <Loaded query={query}>
        {(rows) => (
          <>
            {rows.some((r) => r.adult) && <Notice>{t("portalAccess.adult")}</Notice>}
            {!rows.length && <EmptyState>{t("portalAccess.noGuardians")}</EmptyState>}
            <ul className="plain">
              {rows.map((r) => {
                const works = r.state === "waiting" || r.state === "active";
                return (
                  <li key={r.guardian_id}>
                    <div>
                      <strong>{r.guardian_name}</strong> <Status value={r.state} />
                      <span className="hint">
                        {[
                          t(`students.relations.${r.relationship}`, { defaultValue: r.relationship }),
                          works && t(r.fees ? "portalAccess.withFees" : "portalAccess.withoutFees"),
                          r.username && t("portalAccess.username", { name: r.username }),
                          r.last_sign_in && t("portalAccess.lastSignIn", { date: dates.long(r.last_sign_in) }),
                          r.phone_missing && t("portalAccess.noPhone"),
                        ]
                          .filter(Boolean)
                          .join(", ")}
                      </span>
                    </div>
                    {manages && r.state !== "ended" && (
                      <div className="actions">
                        {works ? (
                          <>
                            {!r.phone_missing && (
                              <Button
                                aria-label={t("portalAccess.letter.makeNamed", { name: r.guardian_name })}
                                isPending={make.pending}
                                onPress={() => void make.run([r.guardian_id])}
                              >
                                {t("portalAccess.letter.make")}
                              </Button>
                            )}
                            <Button
                              kind="quiet"
                              aria-label={t("portalAccess.changeFeesNamed", { name: r.guardian_name })}
                              onPress={() => setAsking({ kind: "fees", row: r })}
                            >
                              {t("portalAccess.changeFees")}
                            </Button>
                            <Button
                              kind="quiet"
                              aria-label={t("portalAccess.endNamed", { name: r.guardian_name })}
                              onPress={() => setAsking({ kind: "end", row: r })}
                            >
                              {t("portalAccess.end")}
                            </Button>
                          </>
                        ) : (
                          <Button aria-label={t("portalAccess.giveNamed", { name: r.guardian_name })} onPress={() => setAsking({ kind: "give", row: r })}>
                            {t("portalAccess.give")}
                          </Button>
                        )}
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          </>
        )}
      </Loaded>
      {asking?.kind === "end" && <End row={asking.row} onClose={() => setAsking(null)} />}
      {asking && asking.kind !== "end" && <Give row={asking.row} onClose={() => setAsking(null)} />}
    </Page>
  );
}

type Props = { row: PortalAccess; onClose: () => void };
const pathOf = (row: PortalAccess) => ({ path: { student_id: row.student_id, guardian_id: row.guardian_id } });

function Give({ row, onClose }: Props) {
  const { t } = useTranslation();
  const works = row.state === "waiting" || row.state === "active";
  const save = useAction(
    (fees: boolean, seen: boolean) =>
      send(
        api.PUT("/students/{student_id}/guardians/{guardian_id}/portal-access", {
          params: pathOf(row),
          body: { version: row.version, fees, ...(seen ? { note_seen: true } : {}) },
        }),
      ),
    { refresh: [PORTAL], success: t("portalAccess.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t(works ? "portalAccess.changeFeesNamed" : "portalAccess.giveNamed", { name: row.guardian_name })} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v.fees === "on", v.note_seen === "on")}>
        {!works && <p>{t("portalAccess.giveText", { name: row.student_name })}</p>}
        <CheckField name="fees" label={t("portalAccess.feesToo")} hint={t("portalAccess.feesHint")} defaultSelected={works ? row.fees : true} />
        {save.error?.code === "restricted_note" && <CheckField name="note_seen" label={t("portal.noteSeen")} />}
        {save.error?.code === "notice_missing" && <LinkButton to="/students/portal-notice">{t("portalAccess.notice.title")}</LinkButton>}
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t(works ? "portalAccess.save" : "portalAccess.give")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function End({ row, onClose }: Props) {
  const { t } = useTranslation();
  const end = useAction(
    () =>
      send(
        api.POST("/students/{student_id}/guardians/{guardian_id}/portal-access/end", {
          params: pathOf(row),
          body: { version: row.version },
        }),
      ),
    { refresh: [PORTAL], success: t("portalAccess.ended"), onDone: onClose },
  );
  return (
    <ConfirmDialog
      title={t("portalAccess.endNamed", { name: row.guardian_name })}
      action={t("portalAccess.end")}
      danger
      pending={end.pending}
      error={end.error}
      onConfirm={() => void end.run()}
      onClose={onClose}
    >
      <p>{t("portalAccess.endText", { name: row.student_name })}</p>
    </ConfirmDialog>
  );
}
