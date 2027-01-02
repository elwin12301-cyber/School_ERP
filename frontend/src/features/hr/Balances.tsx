import { useTranslation } from "react-i18next";

import type { LeaveBalance } from "../../api/client";

/** What is left of each kind of leave. Days are kept in hundredths. */
export function Balances({ items }: { items: LeaveBalance[] }) {
  const { t } = useTranslation();
  if (!items.length) return <p>{t("staffing.leave.noTypes")}</p>;
  return (
    <ul className="plain">
      {items.map((b) => (
        <li key={b.type_id}>
          <span>{b.name}</span>
          <span>{t("staffing.leave.left", { remaining: b.remaining / 100, granted: b.granted / 100 })}</span>
        </li>
      ))}
    </ul>
  );
}
