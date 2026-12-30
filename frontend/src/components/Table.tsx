import { useInfiniteQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { checkSessionStillValid } from "../app/session";
import { useErrorText } from "../app/actions";
import { Button } from "./Button";
import { EmptyState, Loading, Notice } from "./Page";

type PageOf<T> = { items: T[]; next_cursor: string | null };

export function usePages<T>(key: unknown[], load: (cursor?: string) => Promise<PageOf<T>>) {
  return useInfiniteQuery({
    queryKey: key,
    queryFn: async ({ pageParam }) => {
      try {
        return await load(pageParam);
      } catch (error) {
        checkSessionStillValid(error);
        throw error;
      }
    },
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });
}

export type Column<T> = { title: string; cell: (row: T) => ReactNode };

type Props<T> = {
  label: string;
  columns: Column<T>[];
  pages: ReturnType<typeof usePages<T>>;
  rowKey: (row: T) => string;
  empty: string;
  emptyAction?: ReactNode;
};

/** On phones each row becomes a labelled block, so nothing scrolls sideways. */
export function Table<T>({ label, columns, pages, rowKey, empty, emptyAction }: Props<T>) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  if (pages.isPending) return <Loading />;
  if (pages.isError) {
    return (
      <Notice kind="error">
        <p>{errorText(pages.error)}</p>
        <Button onPress={() => void pages.refetch()}>{t("common.tryAgain")}</Button>
      </Notice>
    );
  }
  const rows = pages.data.pages.flatMap((p) => p.items);
  if (!rows.length) return <EmptyState action={emptyAction}>{empty}</EmptyState>;
  return (
    <>
      {/* Explicit roles: changing `display` on phones would otherwise remove the table meaning. */}
      <table role="table" aria-label={label}>
        <thead role="rowgroup">
          <tr role="row">
            {columns.map((c) => (
              <th key={c.title} role="columnheader" scope="col">
                {c.title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody role="rowgroup">
          {rows.map((row) => (
            <tr key={rowKey(row)} role="row">
              {columns.map((c) => (
                <td key={c.title} role="cell" data-title={c.title}>
                  <div>{c.cell(row)}</div>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {pages.hasNextPage && (
        <Button isPending={pages.isFetchingNextPage} onPress={() => void pages.fetchNextPage()}>
          {t("common.showMore")}
        </Button>
      )}
    </>
  );
}
