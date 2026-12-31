import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams, useSearchParams } from "react-router";

import { api, type PromotionPlan, type PromotionResult, type SchoolSection, send } from "../../api/client";
import { useAction, useAnnounce } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, Details, EmptyState, Form, LinkButton, Notice, Page, SelectField, Status } from "../../components";
import { Loaded, useYear } from "../academics/data";
import { REASONS } from "./AdmissionForms";
import { STUDENTS, useRecords, useSection, useSectionName } from "./data";

type Decision = "promote" | "repeat" | "not_continue";
type Choice = { decision: Decision | ""; section_id: string; reason: (typeof REASONS)[number] };

export function PromotionPage() {
  const { id = "" } = useParams();
  return <Loaded query={useSection(id)}>{(section) => <Plan section={section} />}</Loaded>;
}

function Plan({ section }: { section: SchoolSection }) {
  const [params] = useSearchParams();
  const to_year_id = params.get("to") ?? "";
  const plan = useRecords(["promotion", section.id, to_year_id], () =>
    send(
      api.GET("/sections/{section_id}/promotion", {
        params: { path: { section_id: section.id }, query: { to_year_id } },
      }),
    ),
  );
  return <Loaded query={plan}>{(found) => <Decide key={found.section_id} section={section} plan={found} />}</Loaded>;
}

function Decide({ section, plan }: { section: SchoolSection; plan: PromotionPlan }) {
  const { t, i18n } = useTranslation();
  const dates = useDates();
  const navigate = useNavigate();
  const announce = useAnnounce();
  const name = useSectionName();
  const year = useYear(plan.to_year_id).data;
  const [changes, setChanges] = useState<Record<string, Choice>>({});
  const [preview, setPreview] = useState<PromotionResult | null>(null);
  const open = plan.students.filter((s) => s.decision);
  const choice = (id: string): Choice => {
    const proposal = plan.students.find((s) => s.student_id === id);
    const decision = proposal?.decision ?? "";
    return changes[id] ?? { decision, section_id: proposal?.section_id ?? "", reason: "completed" };
  };
  const options = (decision: Decision | "") =>
    plan.sections.filter((s) => (decision === "repeat" ? s.is_same_class : s.is_next_class));

  const save = useAction(
    (asPreview: boolean) =>
      send(
        api.POST("/sections/{section_id}/promotion", {
          params: { path: { section_id: section.id } },
          body: {
            to_year_id: plan.to_year_id,
            preview: asPreview,
            decisions: open.flatMap((s) => {
              const { decision, section_id, reason } = choice(s.student_id);
              if (!decision) return [];
              const leaves = decision === "not_continue";
              return [
                {
                  student_id: s.student_id,
                  decision,
                  section_id: leaves ? null : section_id || null,
                  leaving_reason: leaves ? reason : null,
                },
              ];
            }),
          },
        }),
      ),
    {
      refresh: [STUDENTS],
      onDone: (result) => {
        if (!result.saved) return setPreview(result);
        announce(t("students.promotion.done"));
        void navigate(`/students/sections/${section.id}`);
      },
    },
  );
  const change = (id: string, values: Partial<Choice>) => {
    setPreview(null);
    const next = { ...choice(id), ...values };
    if (values.decision) next.section_id = options(values.decision)[0]?.id ?? "";
    setChanges({ ...changes, [id]: next });
  };
  const problem = (id: string) => {
    const code = preview?.problems.find((p) => p.student_id === id)?.code;
    if (!code) return null;
    return i18n.exists(`students.promotion.problems.${code}`)
      ? t(`students.promotion.problems.${code}`)
      : t("fieldErrors.other");
  };
  return (
    <Page
      title={t("students.promotion.heading", { section: name({ class_name: section.class_name, section_name: section.name }) })}
      actions={<LinkButton to={`/students/sections/${section.id}`}>{t("students.promotion.back")}</LinkButton>}
    >
      <p>{t("students.promotion.text", { year: year?.name ?? "" })}</p>
      {plan.last_class && <Notice>{t("students.promotion.lastClass")}</Notice>}
      {!plan.students.length && <EmptyState>{t("students.emptySection")}</EmptyState>}
      <Form error={save.error} onSubmit={() => void save.run(!preview || preview.problems.length > 0)}>
        <ul className="plain">
          {plan.students.map((s) => {
            const now = choice(s.student_id);
            return (
              <li key={s.student_id} className="work">
                <div>
                  <h3>{s.full_name}</h3>
                  {!s.decision && <Status value="done" />}
                </div>
                {s.decided && <p>{t("students.promotion.decided", { section: name(s.decided) })}</p>}
                {s.leaves_on && <p>{t("students.promotion.leaves", { date: dates.date(s.leaves_on) })}</p>}
                {problem(s.student_id) && <p className="field-error">{problem(s.student_id)}</p>}
                {s.decision && (
                  <div className="filters">
                    <SelectField
                      label={t("students.promotion.decision")}
                      aria-label={t("students.promotion.decisionFor", { name: s.full_name })}
                      value={now.decision}
                      onChange={(e) => change(s.student_id, { decision: e.target.value as Decision })}
                      options={[
                        ...(plan.last_class ? [] : (["promote"] as const)),
                        "repeat" as const,
                        "not_continue" as const,
                        "" as const,
                      ].map((d) => ({ value: d, label: t(`students.promotion.decisions.${d || "later"}`) }))}
                    />
                    {(now.decision === "promote" || now.decision === "repeat") && (
                      <SelectField
                        label={t("students.classAndSection")}
                        aria-label={t("students.promotion.sectionFor", { name: s.full_name })}
                        value={now.section_id}
                        onChange={(e) => change(s.student_id, { section_id: e.target.value })}
                        options={[
                          { value: "", label: t("students.chooseSection") },
                          ...options(now.decision).map((o) => ({ value: o.id, label: name(o) })),
                        ]}
                      />
                    )}
                    {now.decision === "not_continue" && (
                      <SelectField
                        label={t("students.leavingReason")}
                        aria-label={t("students.promotion.reasonFor", { name: s.full_name })}
                        value={now.reason}
                        onChange={(e) => change(s.student_id, { reason: e.target.value as Choice["reason"] })}
                        options={REASONS.map((r) => ({ value: r, label: t(`students.reasons.${r}`) }))}
                      />
                    )}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
        {preview && (
          <div role="status">
            <Notice kind={preview.problems.length ? "error" : "info"}>
              <p>{t(preview.problems.length ? "students.promotion.hasProblems" : "students.promotion.nothingSaved")}</p>
              {preview.full_sections.length > 0 && <p>{t("students.promotion.full")}</p>}
              <Details
                items={[
                  [t("students.promotion.decisions.promote"), preview.promoted],
                  [t("students.promotion.decisions.repeat"), preview.repeated],
                  [t("students.promotion.decisions.not_continue"), preview.not_continuing],
                  [t("students.promotion.undecided"), preview.undecided],
                ]}
              />
            </Notice>
          </div>
        )}
        {open.length > 0 && (
          <div className="actions">
            <Button type="submit" kind="primary" isPending={save.pending}>
              {t(preview && !preview.problems.length ? "students.promotion.confirm" : "students.promotion.check")}
            </Button>
          </div>
        )}
      </Form>
    </Page>
  );
}
