import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams } from "react-router";

import { type AcademicYear, api, send, type YearCopyResult } from "../../api/client";
import { useAction, useAnnounce } from "../../app/actions";
import { nextYear, useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  CheckField,
  Details,
  FieldGroup,
  Form,
  LinkButton,
  Page,
  TextField,
} from "../../components";
import { ACADEMICS, Loaded, useYear } from "./data";
import { readTerms, type TermRow, TermRows } from "./YearForm";

const PARTS = ["class_subjects", "sections", "teachers"] as const;
type Part = (typeof PARTS)[number];

export function CopyYear() {
  const { id = "" } = useParams();
  return <Loaded query={useYear(id)}>{(year) => <Prepare year={year} />}</Loaded>;
}

function Prepare({ year }: { year: AcademicYear }) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const navigate = useNavigate();
  const announce = useAnnounce();
  const offered = PARTS.filter(
    (part) =>
      part === "class_subjects" ||
      (can("section.manage", year.school_id) && (part === "sections" || can("teaching.assign", year.school_id))),
  );
  const [chosen, setChosen] = useState<readonly Part[]>(offered);
  const [rows, setRows] = useState<TermRow[]>([]);
  const [typed, setTyped] = useState<Record<string, string>>({});
  const [preview, setPreview] = useState<YearCopyResult | null>(null);
  const form = useRef<HTMLDivElement>(null);
  // Teachers belong to sections, so they cannot be copied alone.
  const include = chosen.filter((part) => part !== "teachers" || chosen.includes("sections"));

  const copy = useAction(
    (values: Record<string, string>, asPreview: boolean) =>
      send(
        api.POST("/academic-years/{year_id}/copy", {
          params: { path: { year_id: year.id } },
          body: {
            name: values.name ?? "",
            starts_on: values.starts_on ?? "",
            ends_on: values.ends_on ?? "",
            terms: readTerms(rows, values),
            include,
            preview: asPreview,
          },
        }),
      ),
    {
      refresh: [ACADEMICS],
      onDone: (result) => {
        if (!result.year) return setPreview(result);
        announce(t("academics.copy.done", { name: result.year.name }));
        void navigate(`/academics?school=${year.school_id}&year=${result.year.id}`);
      },
    },
  );

  function back() {
    copy.clear();
    setPreview(null);
    window.setTimeout(() => form.current?.querySelector("input")?.focus());
  }

  return (
    <Page
      title={t("academics.copy.title")}
      actions={
        <LinkButton to={`/academics?school=${year.school_id}&year=${year.id}`}>{t("academics.back")}</LinkButton>
      }
    >
      {/* Hidden, not removed, while the preview shows: whatever was typed stays. */}
      <div ref={form} hidden={!!preview}>
        <Form
          error={copy.error}
          onSubmit={(values) => {
            setTyped(values);
            void copy.run(values, true);
          }}
        >
          <p>{t("academics.copy.text", { name: year.name })}</p>
          <TextField
            name="name"
            label={t("academics.yearName")}
            hint={t("academics.yearNameHint")}
            isRequired
            maxLength={200}
          />
          <TextField
            name="starts_on"
            type="date"
            label={t("academics.starts")}
            defaultValue={nextYear(year.starts_on)}
            isRequired
          />
          <TextField
            name="ends_on"
            type="date"
            label={t("academics.ends")}
            defaultValue={nextYear(year.ends_on)}
            isRequired
          />
          <TermRows rows={rows} onChange={setRows} />
          <FieldGroup legend={t("academics.copy.include")} errorName="include" columns={false}>
            <p className="hint">{t("academics.copy.always")}</p>
            {offered.map((part) => (
              <CheckField
                key={part}
                label={t(`academics.copy.parts.${part}`)}
                hint={part === "teachers" ? t("academics.copy.teachersHint") : undefined}
                isSelected={include.includes(part)}
                isDisabled={part === "teachers" && !chosen.includes("sections")}
                onChange={(on) => setChosen(on ? [...chosen, part] : chosen.filter((p) => p !== part))}
              />
            ))}
          </FieldGroup>
          <div className="actions">
            <Button type="submit" kind="primary" isPending={copy.pending && !preview}>
              {t("academics.copy.check")}
            </Button>
          </div>
        </Form>
      </div>
      {preview && (
        <Form error={copy.error} onSubmit={() => void copy.run(typed, false)}>
          <Preview result={preview} values={typed} include={include} />
          <div className="actions">
            <Button type="submit" kind="primary" isPending={copy.pending}>
              {t("academics.copy.confirm")}
            </Button>
            <Button onPress={back}>{t("common.back")}</Button>
          </div>
        </Form>
      )}
    </Page>
  );
}

type PreviewProps = { result: YearCopyResult; values: Record<string, string>; include: readonly Part[] };

function Preview({ result, values, include }: PreviewProps) {
  const { t } = useTranslation();
  const dates = useDates();
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  return (
    <>
      <h2 ref={heading} tabIndex={-1}>
        {t("academics.copy.preview", { name: values.name })}
      </h2>
      <p>{t("academics.copy.nothingSaved")}</p>
      <Details
        items={[
          [t("academics.dates"), dates.range(values.starts_on ?? "", values.ends_on ?? "")],
          [t("academics.classes"), result.classes],
          ...(include.includes("class_subjects")
            ? ([
                [t("academics.copy.classSubjects"), result.class_subjects],
                [t("academics.combinations"), result.combinations],
              ] as [string, number][])
            : []),
          ...(include.includes("sections")
            ? ([[t("academics.sections"), result.sections]] as [string, number][])
            : []),
          ...(include.includes("teachers")
            ? ([[t("academics.copy.assignments"), result.teachers]] as [string, number][])
            : []),
        ]}
      />
      {result.left_out.length > 0 && (
        <div className="rows">
          <h3>{t("academics.copy.leftOut")}</h3>
          <ul className="plain">
            {result.left_out.map((item, i) => (
              <li key={i}>
                <span>
                  {item.name}
                  <span className="hint">{t(`academics.copy.kinds.${item.kind}`)}</span>
                </span>
                <span>{t(`academics.copy.reasons.${item.reason}`)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}
