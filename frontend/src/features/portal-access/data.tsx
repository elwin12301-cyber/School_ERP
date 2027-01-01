import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type PortalAccess, type PortalLetter, send } from "../../api/client";
import { useAction } from "../../app/actions";

/** Every query about access starts with this key, so any change refreshes all of them together. */
export const PORTAL = "portal";

export function usePortal<T>(key: unknown[], load: () => Promise<T>, enabled = true) {
  return useQuery({ queryKey: [PORTAL, ...key], queryFn: load, enabled });
}

/** One account serves all children, so one letter per guardian is enough. */
export const waitingFor = (rows: PortalAccess[]) => [
  ...new Set(rows.filter((r) => r.state === "waiting" && !r.phone_missing).map((r) => r.guardian_id)),
];

/** The codes exist only in this answer, so they stay in memory until the page is left. */
export function useLetters(schoolId: string) {
  const { t } = useTranslation();
  const [letters, setLetters] = useState<PortalLetter[] | null>(null);
  const make = useAction(
    async (guardians: string[]) => {
      const made: PortalLetter[] = [];
      for (let i = 0; i < guardians.length; i += 100) {
        const body = { school_id: schoolId, guardian_ids: guardians.slice(i, i + 100) };
        made.push(...(await send(api.POST("/portal-letters", { body }))));
      }
      return made;
    },
    { refresh: [PORTAL], success: t("portalAccess.letter.made"), onDone: setLetters },
  );
  return { letters, make, close: () => setLetters(null) };
}
