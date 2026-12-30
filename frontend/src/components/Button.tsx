import { Button as AriaButton, type ButtonProps } from "react-aria-components";
import { Link } from "react-router";

type Kind = "primary" | "secondary" | "danger" | "quiet";

export function Button({ kind = "secondary", ...props }: Omit<ButtonProps, "className"> & { kind?: Kind }) {
  return <AriaButton {...props} className={`button ${kind}`} />;
}

export function LinkButton({ to, kind = "secondary", children }: { to: string; kind?: Kind; children: string }) {
  return (
    <Link to={to} className={`button ${kind}`}>
      {children}
    </Link>
  );
}
