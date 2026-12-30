import { type ReactNode, useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";

import { useAnnounce } from "../app/actions";
import { Button } from "./Button";

let firstPage = true;

/** Sets the browser title and moves focus to the heading, so screen readers announce the change. */
export function Page({ title, actions, children }: { title: string; actions?: ReactNode; children: ReactNode }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    document.title = title;
    // A field that asked for focus itself, such as a code field, keeps it.
    const field = heading.current?.closest("main")?.querySelector("input:focus");
    if (!firstPage && !field) heading.current?.focus();
    firstPage = false;
  }, [title]);
  return (
    <>
      <header className="page-header">
        <h1 ref={heading} tabIndex={-1}>
          {title}
        </h1>
        {actions && <div className="actions">{actions}</div>}
      </header>
      {children}
    </>
  );
}

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="section">
      <h2>{title}</h2>
      {children}
    </section>
  );
}

export function Notice({ kind = "info", children }: { kind?: "info" | "error" | "success"; children: ReactNode }) {
  return (
    <div className={`notice ${kind}`} role={kind === "error" ? "alert" : undefined}>
      {children}
    </div>
  );
}

export function EmptyState({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div className="empty">
      <p>{children}</p>
      {action}
    </div>
  );
}

export function Loading() {
  const { t } = useTranslation();
  return (
    <p className="loading" role="status">
      {t("common.loading")}
    </p>
  );
}

export function Status({ value }: { value: string }) {
  const { t } = useTranslation();
  return <span className={`status ${value}`}>{t(`status.${value}`)}</span>;
}

export function Details({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="details">
      {items.map(([term, value]) => (
        <div key={term}>
          <dt>{term}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Copyable({ value, label }: { value: string; label: string }) {
  const { t } = useTranslation();
  const announce = useAnnounce();
  return (
    <div className="copyable">
      <output aria-label={label} dir="ltr">
        {value}
      </output>
      <Button
        onPress={() => void navigator.clipboard.writeText(value).then(() => announce(t("common.copied")))}
      >
        {t("common.copy")}
      </Button>
    </div>
  );
}
