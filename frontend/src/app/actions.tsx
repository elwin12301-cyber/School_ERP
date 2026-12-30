import { useQueryClient } from "@tanstack/react-query";
import { createContext, type ReactNode, use, useCallback, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { ApiError } from "../api/client";
import { ConfirmIdentity } from "../features/account/ConfirmIdentity";
import { checkSessionStillValid } from "./session";

type Services = {
  announce: (message: string) => void;
  confirmIdentity: () => Promise<boolean>;
};
const ServicesContext = createContext<Services>({
  announce: () => undefined,
  confirmIdentity: () => Promise.resolve(false),
});

/** Success messages, and the "confirm it's you" dialog that some actions need. */
export function ActionServices({ children }: { children: ReactNode }) {
  const [message, setMessage] = useState("");
  const [asking, setAsking] = useState(false);
  const answer = useRef<(confirmed: boolean) => void>(undefined);
  const timer = useRef<number>(undefined);

  const announce = useCallback((text: string) => {
    window.clearTimeout(timer.current);
    setMessage(text);
    timer.current = window.setTimeout(() => setMessage(""), 6000);
  }, []);
  const confirmIdentity = useCallback(() => {
    setAsking(true);
    return new Promise<boolean>((resolve) => (answer.current = resolve));
  }, []);

  return (
    <ServicesContext value={{ announce, confirmIdentity }}>
      {children}
      <div className="toast" role="status">
        {message && <p>{message}</p>}
      </div>
      {asking && (
        <ConfirmIdentity
          onClose={(confirmed) => {
            setAsking(false);
            answer.current?.(confirmed);
          }}
        />
      )}
    </ServicesContext>
  );
}

export const useAnnounce = () => use(ServicesContext).announce;

export function useErrorText() {
  const { t } = useTranslation();
  return (error: unknown) => {
    if (error instanceof ApiError && error.message) return error.message;
    const code = error instanceof ApiError && error.code === "offline" ? "offline" : "server";
    return t(`errors.${code}`);
  };
}

type Options<R> = { refresh?: string[]; success?: string; onDone?: (result: R) => void };

/** Runs one change: tracks progress, asks for confirmation of identity if needed, then refreshes. */
export function useAction<A extends unknown[], R>(
  action: (...args: A) => Promise<R>,
  { refresh = [], success, onDone }: Options<R> = {},
) {
  const { announce, confirmIdentity } = use(ServicesContext);
  const client = useQueryClient();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  async function run(...args: A): Promise<void> {
    if (pending) return;
    setPending(true);
    setError(null);
    try {
      let result: R;
      try {
        result = await action(...args);
      } catch (problem) {
        const stale = problem instanceof ApiError && problem.code === "reauthentication_required";
        if (!stale || !(await confirmIdentity())) throw problem;
        result = await action(...args);
      }
      await Promise.all(refresh.map((key) => client.invalidateQueries({ queryKey: [key] })));
      if (success) announce(success);
      onDone?.(result);
    } catch (problem) {
      const known = problem instanceof ApiError ? problem : new ApiError(0, "server_error");
      setError(known);
      checkSessionStillValid(known);
    } finally {
      setPending(false);
    }
  }
  return { run, pending, error, clear: () => setError(null) };
}
