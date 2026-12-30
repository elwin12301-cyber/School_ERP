import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router";

import { type AcademicYear, api, ApiError, send } from "../../api/client";
import { useErrorText } from "../../app/actions";
import { canAnywhere } from "../../app/permissions";
import { useMe } from "../../app/session";
import { Button, Loading, Notice } from "../../components";
import { NotFound } from "../errors/NotFound";
import { useSchools } from "../schools/useSchools";

/** Every academic query starts with this key, so any change refreshes all of them together. */
export const ACADEMICS = "academics";

export function useAcademic<T>(key: string[], load: () => Promise<T>, enabled = true) {
  return useQuery({ queryKey: [ACADEMICS, ...key], queryFn: load, enabled });
}

/** Shows the data, or what stands in its way. An item someone may not see looks like a missing one. */
export function Loaded<T>({ query, children }: { query: UseQueryResult<T>; children: (data: T) => ReactNode }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  if (query.data !== undefined) return children(query.data);
  if (query.error instanceof ApiError && [404, 422].includes(query.error.status)) return <NotFound />;
  if (query.isError) {
    return (
      <Notice kind="error">
        <p>{errorText(query.error)}</p>
        <Button onPress={() => void query.refetch()}>{t("common.tryAgain")}</Button>
      </Notice>
    );
  }
  return <Loading />;
}

/**
 * The version of an item that the person has seen: the one from when the form opened, or the newer
 * one shown after a refused save. Loading in the background must not pass for having seen it.
 */
export function useSeenVersion(version: number, error: ApiError | null): number {
  const [seen, setSeen] = useState(version);
  if (error?.code === "changed" && version !== seen) {
    setSeen(version);
    return version;
  }
  return seen;
}

/** Schools whose academic setup this person may see, and the one chosen in the address. */
export function useChosenSchool() {
  const me = useMe();
  const [params] = useSearchParams();
  const query = useSchools();
  const schools = (query.data ?? []).filter(
    (s) =>
      canAnywhere({ ...me, permissions: me.permissions.filter((p) => !p.school_id || p.school_id === s.id) }, "academic.view"),
  );
  return { query, schools, school: schools.find((s) => s.id === params.get("school")) ?? schools[0] };
}

export const useYears = (school_id: string | undefined) =>
  useAcademic(
    ["years", school_id ?? ""],
    () =>
      send(
        api.GET("/schools/{school_id}/academic-years", { params: { path: { school_id: school_id ?? "" } } }),
      ),
    school_id !== undefined,
  );

export const useYear = (year_id: string) =>
  useAcademic(["year", year_id], () =>
    send(api.GET("/academic-years/{year_id}", { params: { path: { year_id } } })),
  );

/** The current year. Without one, the next planned year. */
export const usualYear = (years: AcademicYear[]) =>
  years.find((y) => y.status === "current") ??
  [...years].reverse().find((y) => y.status === "planned") ??
  years[0];

/** Whether the setup of a year may still change. */
export const isOpen = (year: AcademicYear) => year.status !== "closed";

export const useBoards = (school_id: string) =>
  useAcademic(["boards", school_id], () =>
    send(api.GET("/schools/{school_id}/boards", { params: { path: { school_id } } })),
  );

export const useClasses = (school_id: string) =>
  useAcademic(["classes", school_id], () =>
    send(api.GET("/schools/{school_id}/classes", { params: { path: { school_id } } })),
  );

export const useSections = (year_id: string, class_id?: string) =>
  useAcademic(["sections", year_id, class_id ?? ""], () =>
    send(
      api.GET("/academic-years/{year_id}/sections", {
        params: { path: { year_id }, query: class_id ? { class_id } : {} },
      }),
    ),
  );

type Named = { name: string; board_name: string };

/** Classes of a school with several boards are always shown with their board. */
export function useClassName(all: Named[]) {
  const { t } = useTranslation();
  const several = new Set(all.map((c) => c.board_name)).size > 1;
  return (item: Named) =>
    several ? t("academics.classWithBoard", { name: item.name, board: item.board_name }) : item.name;
}

/** Text typed as "A, B, C". */
export const listed = (value: string | undefined) =>
  (value ?? "").split(",").map((v) => v.trim()).filter(Boolean);

export const useSubjects = (school_id: string) =>
  useAcademic(["subjects", school_id], () =>
    send(api.GET("/schools/{school_id}/subjects", { params: { path: { school_id } } })),
  );

/** The classes of one year, under the names they had then. */
export const useYearClasses = (year_id: string) =>
  useAcademic(["year-classes", year_id], () =>
    send(api.GET("/academic-years/{year_id}/classes", { params: { path: { year_id } } })),
  );
