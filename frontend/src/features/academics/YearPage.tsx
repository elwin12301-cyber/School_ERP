import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams } from "react-router";

import { type AcademicYear, api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import {
  Button,
  ConfirmDialog,
  Details,
  EmptyState,
  LinkButton,
  Notice,
  Page,
  Section,
  Status,
} from "../../components";
import { ACADEMICS, isOpen, Loaded, useYear, useYears } from "./data";
import { YearForm } from "./YearForm";

export function YearPage() {
  const { id = "" } = useParams();
  return <Loaded query={useYear(id)}>{(year) => <YearDetails year={year} />}</Loaded>;
}

type Asking = "edit" | "current" | "reopen" | "close" | "delete" | null;

function YearDetails({ year }: { year: AcademicYear }) {
  const { t } = useTranslation();
  const dates = useDates();
  const { can } = usePermissions();
  const [asking, setAsking] = useState<Asking>(null);
  const manages = can("academic.manage", year.school_id);
  const reopens = can("academic.reopen");
  const close = () => setAsking(null);
  return (
    <Page
      title={year.name}
      actions={
        <LinkButton to={`/academics?school=${year.school_id}&year=${year.id}`}>{t("academics.back")}</LinkButton>
      }
    >
      {year.status === "closed" && <Notice>{t("academics.closedNotice")}</Notice>}
      {year.status === "reopened" && <Notice>{t("academics.reopenedNotice")}</Notice>}
      {year.status === "current" && year.ended && (
        <Notice>{t("academics.ended", { date: dates.date(year.ends_on) })}</Notice>
      )}
      <Details
        items={[
          [t("users.status"), <Status value={year.status} />],
          [t("academics.dates"), dates.range(year.starts_on, year.ends_on)],
        ]}
      />
      <Section title={t("academics.terms")}>
        {year.terms.length ? (
          <ul className="plain">
            {year.terms.map((term) => (
              <li key={term.id}>
                <span>
                  {term.name} {term.id === year.current_term_id && <Status value="current" />}
                </span>
                <span>{dates.range(term.starts_on, term.ends_on)}</span>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState>{t("academics.noTerms")}</EmptyState>
        )}
      </Section>
      {(manages || reopens) && (
        <div className="actions">
          {manages && ["planned", "reopened"].includes(year.status) && (
            <Button kind="primary" onPress={() => setAsking("current")}>
              {t("academics.makeCurrent")}
            </Button>
          )}
          {manages && isOpen(year) && (
            <Button onPress={() => setAsking("edit")}>{t("academics.editYear")}</Button>
          )}
          {manages && (
            <LinkButton to={`/academics/years/${year.id}/copy`}>{t("academics.copy.title")}</LinkButton>
          )}
          {reopens && year.status === "closed" && (
            <Button onPress={() => setAsking("reopen")}>{t("academics.reopen")}</Button>
          )}
          {reopens && year.status === "reopened" && (
            <Button onPress={() => setAsking("close")}>{t("academics.close")}</Button>
          )}
          {manages && year.status === "planned" && (
            <Button kind="quiet" onPress={() => setAsking("delete")}>
              {t("academics.deleteYear")}
            </Button>
          )}
        </div>
      )}
      {asking === "edit" && <YearForm schoolId={year.school_id} year={year} onClose={close} />}
      {asking === "current" && <MakeCurrent year={year} onClose={close} />}
      {(asking === "reopen" || asking === "close" || asking === "delete") && (
        <Confirm key={asking} change={asking} year={year} onClose={close} />
      )}
    </Page>
  );
}

function MakeCurrent({ year, onClose }: { year: AcademicYear; onClose: () => void }) {
  const { t } = useTranslation();
  const years = useYears(year.school_id);
  const earlier = years.data?.find((y) => y.status === "current");
  const [undecided, setUndecided] = useState(0);
  const save = useAction(
    (undecided_students: number) =>
      send(
        api.POST("/academic-years/{year_id}/make-current", {
          params: { path: { year_id: year.id } },
          body: { version: year.version, closes_year_id: earlier?.id ?? null, undecided_students },
        }),
      ),
    { refresh: [ACADEMICS], success: t("academics.nowCurrent", { name: year.name }), onDone: onClose },
  );
  // The number is confirmed by pressing the button again after seeing it.
  const found = Number(save.error?.fields.students ?? 0);
  if (save.error?.code === "students_undecided" && found !== undecided) setUndecided(found);
  if (!years.data) return null;
  return (
    <ConfirmDialog
      title={t("academics.makeCurrentTitle", { name: year.name })}
      action={t("academics.makeCurrent")}
      pending={save.pending}
      error={save.error}
      onConfirm={() => void save.run(undecided)}
      onClose={onClose}
    >
      <p>{earlier ? t("academics.closesYear", { name: earlier.name }) : t("academics.closesNone")}</p>
      {undecided > 0 && <Notice>{t("academics.undecidedStudents", { count: undecided })}</Notice>}
    </ConfirmDialog>
  );
}

function Confirm({ change, year, onClose }: { change: "reopen" | "close" | "delete"; year: AcademicYear; onClose: () => void }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const params = { path: { year_id: year.id } };
  const texts = {
    reopen: ["academics.reopen", "academics.reopenText", "academics.reopened"],
    close: ["academics.close", "academics.closeText", "academics.closedAgain"],
    delete: ["academics.deleteYear", "academics.deleteYearText", "academics.yearDeleted"],
  }[change] as [string, string, string];
  const save = useAction(
    async (reason: string) => {
      if (change === "reopen") await send(api.POST("/academic-years/{year_id}/reopen", { params, body: { reason } }));
      if (change === "close") await send(api.POST("/academic-years/{year_id}/close", { params }));
      if (change === "delete") {
        await send(api.DELETE("/academic-years/{year_id}", { params }));
        // Leave first, so that the page does not ask for the deleted year again.
        void navigate(`/academics?school=${year.school_id}`);
      }
    },
    { refresh: [ACADEMICS], success: t(texts[2]), onDone: onClose },
  );
  return (
    <ConfirmDialog
      title={t(texts[0])}
      action={t(texts[0])}
      askReason={change === "reopen"}
      danger={change === "delete"}
      pending={save.pending}
      error={save.error}
      onConfirm={(reason) => void save.run(reason)}
      onClose={onClose}
    >
      {t(texts[1], { name: year.name })}
    </ConfirmDialog>
  );
}
