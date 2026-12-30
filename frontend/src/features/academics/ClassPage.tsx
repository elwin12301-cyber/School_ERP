import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import type { AcademicYear, SchoolClass, SchoolSection } from "../../api/client";
import { usePermissions } from "../../app/permissions";
import { Button, Details, EmptyState, LinkButton, Notice, Page, Section, Status } from "../../components";
import { NotFound } from "../errors/NotFound";
import { useSchools } from "../schools/useSchools";
import { isOpen, Loaded, useClasses, useSections, useYear } from "./data";
import { AddSections, EditSection } from "./SectionForm";

export function ClassPage() {
  const { id = "", classId = "" } = useParams();
  return <Loaded query={useYear(id)}>{(year) => <InYear year={year} classId={classId} />}</Loaded>;
}

function InYear({ year, classId }: { year: AcademicYear; classId: string }) {
  const classes = useClasses(year.school_id);
  return (
    <Loaded query={classes}>
      {(list) => {
        const item = list.find((c) => c.id === classId);
        return item ? <ClassDetails year={year} item={item} /> : <NotFound />;
      }}
    </Loaded>
  );
}

function ClassDetails({ year, item }: { year: AcademicYear; item: SchoolClass }) {
  const { t } = useTranslation();
  return (
    <Page
      title={item.name}
      actions={
        <LinkButton to={`/academics?school=${year.school_id}&year=${year.id}`}>{t("academics.back")}</LinkButton>
      }
    >
      {!isOpen(year) && <Notice>{t("academics.closedNotice")}</Notice>}
      <Details
        items={[
          [t("academics.year"), year.name],
          [t("academics.board"), item.board_name],
        ]}
      />
      <Sections year={year} classId={item.id} active={item.status === "active"} />
    </Page>
  );
}

function Sections({ year, classId, active }: { year: AcademicYear; classId: string; active: boolean }) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const school = useSchools().data?.find((s) => s.id === year.school_id);
  const sections = useSections(year.id, classId);
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<string | null>(null);
  const campuses = school?.campuses ?? [];
  const changeable = (campusId: string) =>
    isOpen(year) &&
    school?.status === "active" &&
    campuses.some((c) => c.id === campusId && c.status === "active") &&
    can("section.manage", year.school_id, campusId);
  const open = campuses.filter((c) => changeable(c.id));
  return (
    <Loaded query={sections}>
      {(list) => {
        const chosen = list.find((s) => s.id === editing);
        const shown = campuses.filter((c) => list.some((s) => s.campus_id === c.id));
        return (
          <Section title={t("academics.sections")}>
            {!list.length && <EmptyState>{t("academics.noSections")}</EmptyState>}
            {shown.map((campus) => (
              <div key={campus.id}>
                {campuses.length > 1 && <h3>{campus.name}</h3>}
                <ul className="plain">
                  {list
                    .filter((s) => s.campus_id === campus.id)
                    .map((section) => (
                      <SectionRow
                        key={section.id}
                        section={section}
                        onEdit={changeable(campus.id) ? () => setEditing(section.id) : undefined}
                      />
                    ))}
                </ul>
              </div>
            ))}
            {active && open.length > 0 && (
              <div>
                <Button kind={list.length ? "secondary" : "primary"} onPress={() => setAdding(true)}>
                  {t("academics.addSections")}
                </Button>
              </div>
            )}
            {adding && (
              <AddSections yearId={year.id} classId={classId} campuses={open} onClose={() => setAdding(false)} />
            )}
            {chosen && (
              <EditSection
                key={chosen.id}
                section={chosen}
                onClose={() => setEditing(null)}
                onDeleted={() => setEditing(null)}
              />
            )}
          </Section>
        );
      }}
    </Loaded>
  );
}

function SectionRow({ section, onEdit }: { section: SchoolSection; onEdit?: () => void }) {
  const { t } = useTranslation();
  const name = section.name ?? t("academics.unnamed");
  const details = [
    section.capacity !== null && t("academics.seats", { count: section.capacity }),
    section.medium,
    section.room && t("academics.roomNamed", { room: section.room }),
  ].filter(Boolean);
  return (
    <li>
      <span>
        {name} {section.status === "inactive" && <Status value="inactive" />}
        {details.length > 0 && <span className="hint">{details.join(", ")}</span>}
      </span>
      {onEdit && (
        <Button aria-label={t("academics.editSectionNamed", { name })} onPress={onEdit}>
          {t("common.edit")}
        </Button>
      )}
    </li>
  );
}
