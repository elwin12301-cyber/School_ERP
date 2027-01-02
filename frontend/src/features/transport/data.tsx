import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { Loading, Page } from "../../components";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";

/** Every query of transport starts with this key, so any change refreshes them together. */
export const TRANSPORT = "transport";

export function useTransport<T>(key: unknown[], load: () => Promise<T>, enabled = true) {
  return useQuery({ queryKey: [TRANSPORT, ...key], queryFn: load, enabled, retry: false });
}

type PlaceProps = {
  title: string;
  code: string;
  actions?: ReactNode;
  children: (found: ReturnType<typeof useStudentSchools>, schoolId: string) => ReactNode;
};

/** A page about one school, chosen at the top by people who work with several. */
export function SchoolPage({ title, code, actions, children }: PlaceProps) {
  const { t } = useTranslation();
  const found = useStudentSchools(code);
  if (found.query.isPending) return <Loading />;
  if (!found.school) return <NotFound />;
  return (
    <Page title={t(title)} actions={actions}>
      <SchoolChoice found={found} />
      <div key={found.school.id}>{children(found, found.school.id)}</div>
    </Page>
  );
}

export const today = () => new Date().toLocaleDateString("en-CA");
