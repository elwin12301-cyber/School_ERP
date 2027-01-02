import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { NavLink, useParams } from "react-router";

import { api, type FamilyChild, send } from "../../api/client";
import { Page } from "../../components";
import { Loaded } from "../academics/data";
import { NotFound } from "../errors/NotFound";
import { useSectionName } from "../students/data";

/** Every query of the family pages starts with this key, so any change refreshes them together. */
export const FAMILY = "family";

export function useFamilyData<T>(key: unknown[], load: () => Promise<T>, enabled = true) {
  return useQuery({ queryKey: [FAMILY, ...key], queryFn: load, enabled });
}

export const useFamily = (enabled = true) => useFamilyData(["home"], () => send(api.GET("/family")), enabled);

export const useFees = (student_id: string) =>
  useFamilyData(["fees", student_id], () => send(api.GET("/family/children/{student_id}/fees", { params: { path: { student_id } } })));

/** The child in the address. A child without access looks like one that does not exist. */
export function WithChild({ children }: { children: (child: FamilyChild) => ReactNode }) {
  const { child: id } = useParams();
  return (
    <Loaded query={useFamily()}>
      {(family) => {
        const child = family.children.find((c) => c.student_id === id);
        return child ? children(child) : <NotFound />;
      }}
    </Loaded>
  );
}

const PAGES = ["attendance", "results", "exams", "fees", "leave", "transport", "library", "messages"] as const;

type Props = { child: FamilyChild; title: string; actions?: ReactNode; children: ReactNode };

/** Every page about a child: whose it is, and the way to the others. */
export function ChildPage({ child, title, actions, children }: Props) {
  const { t } = useTranslation();
  const name = useSectionName();
  const place = child.class_name ? name({ class_name: child.class_name, section_name: child.section_name }) : null;
  return (
    <Page title={title} actions={actions}>
      <p className="child-line">{[child.full_name !== title && child.full_name, place, child.school_name].filter(Boolean).join(", ")}</p>
      <nav className="tabs no-print" aria-label={t("family.pagesOf", { name: child.full_name })}>
        <NavLink to={`/family/${child.student_id}`} end>
          {t("family.overview")}
        </NavLink>
        {PAGES.filter((p) => p !== "fees" || child.fees).map((p) => (
          <NavLink key={p} to={`/family/${child.student_id}/${p}`}>
            {t(`family.${p}.title`)}
          </NavLink>
        ))}
      </nav>
      {children}
    </Page>
  );
}
