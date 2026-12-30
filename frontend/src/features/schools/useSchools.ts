import { useQuery } from "@tanstack/react-query";

import { api, send } from "../../api/client";
import { usePermissions } from "../../app/permissions";

/** Schools and campuses this person may see. */
export function useSchools() {
  const { canAnywhere } = usePermissions();
  return useQuery({
    queryKey: ["schools"],
    queryFn: () => send(api.GET("/schools")),
    enabled: canAnywhere("school.view"),
  });
}
