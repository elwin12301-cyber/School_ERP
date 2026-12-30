import { useQueryClient } from "@tanstack/react-query";
import { type ReactNode, useEffect } from "react";
import { useTranslation } from "react-i18next";

import type { ApiError } from "../api/client";
import { Details, Notice } from "./Page";

type Props = { error: ApiError | null; refresh: string; items: [string, ReactNode][] };

/**
 * For a save refused because someone else saved first. Loads the newer values and shows them, while
 * the form keeps what was typed. The parent must read the item from the query named in `refresh`.
 */
export function ChangedNotice({ error, refresh, items }: Props) {
  const { t } = useTranslation();
  const client = useQueryClient();
  const changed = error?.code === "changed";
  useEffect(() => {
    if (changed) void client.invalidateQueries({ queryKey: [refresh] });
  }, [changed, error, client, refresh]);
  if (!changed) return null;
  return (
    <Notice>
      <p>{t("common.changedNow")}</p>
      <Details items={items} />
    </Notice>
  );
}
