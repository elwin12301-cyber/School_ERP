import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router";

import { api, type Enquiry, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { usePermissions } from "../../app/permissions";
import { Button, CheckField, EmptyState, Form, LinkButton, Loading, Notice, Page, SelectField, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { ChildFields, childValues } from "../apply/ChildFields";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { ADMISSIONS, useNotice, useRounds } from "./data";

export function EnterApplication() {
  const { t } = useTranslation();
  const found = useStudentSchools("admission.handle");
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page title={t("admissions.list.enter")} actions={<LinkButton to={`/applications?school=${found.school.id}`}>{t("admissions.back")}</LinkButton>}>
      <SchoolChoice found={found} />
      <Entry key={found.school.id} schoolId={found.school.id} />
    </Page>
  );
}

function Entry({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  // Whoever enquired already gave these (Story 8), so they are not typed again.
  const enquiry = (useLocation().state as { enquiry?: Enquiry } | null)?.enquiry;
  const { can } = usePermissions();
  const rounds = useRounds(schoolId);
  const notice = useNotice(schoolId);
  const [classId, setClassId] = useState("");
  const [twice, setTwice] = useState(false);
  const save = useAction(
    async (v: Record<string, string>, round_class_id: string, notice_number: number) => {
      const body = {
        ...childValues(v),
        round_class_id,
        notice_number,
        source: (v.source === "state" ? "state" : "office") as "state" | "office",
        late_reason: v.late_reason?.trim() || undefined,
        confirm_duplicate: twice,
        enquiry_id: enquiry?.id,
      };
      return send(api.POST("/admissions/schools/{school_id}/applications", { params: { path: { school_id: schoolId } }, body }));
    },
    { refresh: [ADMISSIONS], success: t("admissions.saved"), onDone: (answer) => void navigate(`/applications/${answer.id}`) },
  );
  const open = (rounds.data ?? []).filter((r) => r.status !== "draft" && can("admission.handle", schoolId, r.campus_id));
  const round = open.find((r) => r.classes.some((c) => c.id === classId)) ?? open.find((r) => r.classes.length);
  const chosen = round?.classes.find((c) => c.id === classId) ?? round?.classes[0];
  return (
    <Loaded query={rounds}>
      {() =>
        !round || !chosen ? (
          <EmptyState>{t("admissions.list.noRound")}</EmptyState>
        ) : (
          <Loaded query={notice}>
            {(text) => (
              <Form error={save.error} onSubmit={(v) => void save.run(v, chosen.id, text.number)}>
                <Notice>
                  <p>{t("admissions.list.readNotice")}</p>
                  <p className="prewrap">{text.text}</p>
                </Notice>
                <SelectField
                  label={t("apply.class")}
                  value={chosen.id}
                  onChange={(e) => setClassId(e.target.value)}
                  options={open.flatMap((r) => r.classes.map((c) => ({ value: c.id, label: `${c.class_name}, ${r.name}` })))}
                />
                <SelectField
                  name="source"
                  label={t("admissions.list.source")}
                  options={(["office", "state"] as const).map((s) => ({ value: s, label: t(`admissions.sources.${s}`) }))}
                />
                <TextField name="late_reason" label={t("admissions.list.lateReason")} hint={t("admissions.list.lateReasonHint")} maxLength={500} />
                <ChildFields
                  now={enquiry && { full_name: enquiry.child_name ?? "", guardians: [{ name: enquiry.contact_name, relationship: "guardian", phone: enquiry.phone }] }}
                  socialCategory={can("student.view_restricted", schoolId)} />
                {(save.error?.code === "possible_duplicate" || twice) && (
                  <CheckField label={t("admissions.list.sendAnyway")} isSelected={twice} onChange={setTwice} />
                )}
                <div className="actions">
                  <Button type="submit" kind="primary" isPending={save.pending}>
                    {t("admissions.save")}
                  </Button>
                </div>
              </Form>
            )}
          </Loaded>
        )
      }
    </Loaded>
  );
}
