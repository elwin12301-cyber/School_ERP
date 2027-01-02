import { Button as AriaButton, type ButtonProps } from "react-aria-components";
import { Link } from "react-router";

type Kind = "primary" | "secondary" | "danger" | "quiet";

export function Button({ kind = "secondary", ...props }: Omit<ButtonProps, "className"> & { kind?: Kind }) {
  return <AriaButton {...props} className={`button ${kind}`} />;
}

export function LinkButton({ to, kind = "secondary", state, children }: { to: string; kind?: Kind; state?: unknown; children: string }) {
  return (
    <Link to={to} state={state} className={`button ${kind}`}>
      {children}
    </Link>
  );
}
