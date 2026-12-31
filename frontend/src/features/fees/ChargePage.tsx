import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, Details, EmptyState, Form, LinkButton, Loading, Notice, Page, Section, SelectField } from "../../components";
import { Loaded, usualYear, useYears } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";
import { FEES, useFeePlan, useFees, useMoney } from "./data";

export function ChargePage() {
  const { t } = useTranslation();
  const found = useStudentSchools("fee.charge");
  const years = useYears(found.school?.id);
  const [campus, setCampus] = useState("");
  const [year, setYear] = useState("");
  const chosen = found.campuses.find((c) => c.id === campus) ?? found.campuses[0];
  const yearId = year || (years.data ? usualYear(years.data)?.id : undefined);
  if (found.query.isPending || years.isPending) return <Loading />;
  if (!found.school || !chosen) return <NotFound />;
  return (
    <Page title={t("fees.charge.title")} actions={<LinkButton to="/fees">{t("fees.back")}</LinkButton>}>
      <div className="filters">
        <SchoolChoice found={found} />
        {found.campuses.length > 1 && (
          <SelectField
            label={t("academics.campus")}
            value={chosen.id}
            onChange={(e) => setCampus(e.target.value)}
            options={found.campuses.map((c) => ({ value: c.id, label: c.name }))}
          />
        )}
        <SelectField
          label={t("academics.year")}
          value={yearId}
          onChange={(e) => setYear(e.target.value)}
          options={(years.data ?? []).map((y) => ({ value: y.id, label: y.name }))}
        />
      </div>
      {yearId ? <Charge key={`${chosen.id} ${yearId}`} campusId={chosen.id} yearId={yearId} /> : <EmptyState>{t("students.import.noYear")}</EmptyState>}
    </Page>
  );
}

type Result = { students: number; charges: number; total: number; already_charged: number };

function Charge({ campusId, yearId }: { campusId: string; yearId: string }) {
  const { t } = useTranslation();
  const money = useMoney();
  const plan = useFeePlan(yearId);
  const [classId, setClassId] = useState("");
  const [preview, setPreview] = useState<Result | null>(null);
  const classes = plan.data?.classes.filter((c) => c.amounts.length) ?? [];
  const chosen = classId || (classes[0]?.class_id ?? "");
  const save = useAction(
    (asPreview: boolean) =>
      send(
        api.POST("/campuses/{campus_id}/fee-charges", {
          params: { path: { campus_id: campusId } },
          body: { year_id: yearId, class_id: chosen, preview: asPreview },
        }),
      ).then((result) => ({ result, asPreview })),
    { refresh: [FEES], onDone: ({ result, asPreview }) => setPreview(asPreview ? result : null) },
  );
  const [saved, setSaved] = useState(0);
  const misses = useFees(["mismatches", campusId, yearId, saved], () =>
    send(api.GET("/campuses/{campus_id}/fee-mismatches", { params: { path: { campus_id: campusId }, query: { year_id: yearId } } })),
  );
  return (
    <>
      <Loaded query={plan}>
        {() =>
          classes.length ? (
            <Form
              error={save.error}
              onSubmit={() => {
                const confirming = !!preview && preview.charges > 0;
                void save.run(!confirming).then(() => confirming && setSaved(saved + 1));
              }}
            >
              <SelectField
                label={t("students.class")}
                value={chosen}
                onChange={(e) => {
                  setClassId(e.target.value);
                  setPreview(null);
                }}
                options={classes.map((c) => ({ value: c.class_id, label: `${c.class_name}, ${money(c.total)}` }))}
              />
              {preview && (
                <div role="status">
                  <Notice>
                    <p>{t(preview.charges ? "fees.charge.nothingSaved" : "fees.charge.nobody")}</p>
                    <Details
                      items={[
                        [t("students.title"), preview.students],
                        [t("fees.charge.charges"), preview.charges],
                        [t("fees.charge.total"), money(preview.total)],
                        [t("fees.charge.already"), preview.already_charged],
                      ]}
                    />
                  </Notice>
                </div>
              )}
              {saved > 0 && !preview && <Notice kind="success">{t("fees.charge.done")}</Notice>}
              <div className="actions">
                <Button type="submit" kind="primary" isPending={save.pending}>
                  {t(preview?.charges ? "fees.charge.confirm" : "fees.charge.check")}
                </Button>
              </div>
            </Form>
          ) : (
            <EmptyState action={<LinkButton to="/fees/setup">{t("fees.setup.title")}</LinkButton>}>{t("fees.charge.noPlan")}</EmptyState>
          )
        }
      </Loaded>
      <Section title={t("fees.charge.mismatches")}>
        <p>{t("fees.charge.mismatchText")}</p>
        <Loaded query={misses}>
          {(rows) =>
            rows.length ? (
              <>
              {rows.length > 200 && <p>{t("fees.charge.first", { shown: 200, count: rows.length })}</p>}
              <ul className="plain">
                {rows.slice(0, 200).map((m) => (
                  <li key={m.student_id}>
                    <span>
                      <Link to={`/fees/students/${m.student_id}`}>{m.full_name}</Link>
                      <span className="hint">
                        {m.class_name}, {t(`fees.charge.kinds.${m.kind}`)}
                      </span>
                    </span>
                    <span>{t("fees.charge.difference", { charged: money(m.charged), planned: money(m.planned) })}</span>
                  </li>
                ))}
              </ul>
              </>
            ) : (
              <EmptyState>{t("fees.charge.allMatch")}</EmptyState>
            )
          }
        </Loaded>
      </Section>
    </>
  );
}
