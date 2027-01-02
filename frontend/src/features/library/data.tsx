import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Loading, Page, SelectField } from "../../components";
import { NotFound } from "../errors/NotFound";
import { SchoolChoice, useStudentSchools } from "../students/data";

/** Every query of the library starts with this key, so any change refreshes them together. */
export const LIBRARY = "library";

export function useLibrary<T>(key: unknown[], load: () => Promise<T>, enabled = true) {
  return useQuery({ queryKey: [LIBRARY, ...key], queryFn: load, enabled, retry: false });
}

export type Place = { schoolId: string; campusId: string; campuses: { id: string; name: string }[] };

/** A page about one campus of a school, chosen at the top by people who work with several. */
export function LibraryPlace({ title, code, children }: { title: string; code: string; children: (place: Place) => ReactNode }) {
  const { t } = useTranslation();
  const found = useStudentSchools(code);
  const [chosen, setChosen] = useState("");
  if (found.query.isPending) return <Loading />;
  const campus = found.campuses.find((c) => c.id === chosen) ?? found.campuses[0];
  if (!found.school || !campus) return <NotFound />;
  return (
    <Page title={t(title)}>
      <SchoolChoice found={found} />
      {found.campuses.length > 1 && (
        <SelectField
          label={t("library.campus")}
          value={campus.id}
          onChange={(e) => setChosen(e.target.value)}
          options={found.campuses.map((c) => ({ value: c.id, label: c.name }))}
        />
      )}
      <div key={campus.id}>{children({ schoolId: found.school.id, campusId: campus.id, campuses: found.campuses })}</div>
    </Page>
  );
}

export const asBase64 = (file: File) =>
  new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1] ?? "");
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
