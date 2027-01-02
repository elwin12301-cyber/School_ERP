import { useTranslation } from "react-i18next";

import type { SalarySlip } from "../../api/client";
import { useMoney } from "../fees/data";

const GROUPS = ["earning", "deduction", "employer"] as const;

/** One salary slip, line by line. Lines the system adds have names that begin with "@". */
export function SlipView({ slip }: { slip: SalarySlip }) {
  const { t } = useTranslation();
  const money = useMoney();
  const name = (text: string) => (text.startsWith("@") ? t(`staffing.pay.lines.${text.slice(1)}`) : text);
  return (
    <>
      <p>{t("staffing.pay.daysLine", { paid: slip.days_paid / 100, unpaid: slip.days_unpaid / 100 })}</p>
      {GROUPS.map((kind) => {
        const lines = slip.lines.filter((l) => l.kind === kind);
        if (!lines.length) return null;
        return (
          <div key={kind}>
            <h3>{t(`staffing.pay.kinds.${kind}`)}</h3>
            <ul className="plain">
              {lines.map((line, i) => (
                <li key={i}>
                  <span>
                    {name(line.name)}
                    {line.basis && <span className="hint"> {line.basis}</span>}
                  </span>
                  <span>{money(line.amount)}</span>
                </li>
              ))}
            </ul>
          </div>
        );
      })}
      <p>
        <strong>{t("staffing.pay.netOf", { amount: money(slip.net) })}</strong>
      </p>
    </>
  );
}
