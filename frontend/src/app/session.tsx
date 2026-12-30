import { QueryClient, useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, use } from "react";

import { api, ApiError, type Me, send, type Step } from "../api/client";

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 10_000,
      retry: (count, error) =>
        count < 2 && error instanceof ApiError && (error.status === 0 || error.status >= 500),
    },
  },
});

export type SessionState =
  | { kind: "signed_out" }
  | { kind: "step"; step: Step }
  | { kind: "signed_in"; me: Me };

export async function loadSession(): Promise<SessionState> {
  try {
    return { kind: "signed_in", me: await send(api.GET("/me")) };
  } catch (error) {
    if (!(error instanceof ApiError)) throw error;
    if (error.status === 401) return { kind: "signed_out" };
    if (error.code === "sign_in_incomplete") {
      return { kind: "step", step: (error.fields.step as Step | undefined) ?? "verify_mfa" };
    }
    throw error;
  }
}

export const useSession = () =>
  useQuery({ queryKey: ["session"], queryFn: loadSession, staleTime: 60_000 });

export const useOrganizationContext = () =>
  useQuery({
    queryKey: ["context"],
    queryFn: () => send(api.GET("/auth/context")),
    staleTime: Infinity,
  });

/** Asks the server who is signed in, and forgets everything loaded for the previous person. */
export function useRestartSession() {
  const client = useQueryClient();
  return async () => {
    client.removeQueries({ predicate: (q) => !["session", "context"].includes(q.queryKey[0] as string) });
    await client.fetchQuery({ queryKey: ["session"], queryFn: loadSession, staleTime: 0 });
  };
}

export const MeContext = createContext<Me | null>(null);

export function useMe(): Me {
  const me = use(MeContext);
  if (!me) throw new Error("useMe needs a signed-in person");
  return me;
}

/** Problems that change the whole screen rather than one form. */
export function checkSessionStillValid(error: unknown) {
  if (!(error instanceof ApiError)) return;
  if (error.code === "organization_suspended") {
    void queryClient.invalidateQueries({ queryKey: ["context"] });
  } else if (error.code === "not_signed_in" || error.code === "sign_in_incomplete") {
    void queryClient.invalidateQueries({ queryKey: ["session"] });
  }
}
