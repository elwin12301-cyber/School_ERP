import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, Dialog, Notice, Section } from "../../components";
import { useMoney } from "../fees/data";
import { saveFile } from "../students/data";
import { useHrData, useMonthName } from "./data";
import { SlipView } from "./SlipView";

/** A staff member's own salary slips. */
export function MySlips() {
  const { t } = useTranslation();
  const money = useMoney();
  const monthName = useMonthName();
  const [open, setOpen] = useState<string | null>(null);
  const list = useHrData(["slips", "mine"], () => send(api.GET("/me/staff/slips")));
  return (
    <Section title={t("staffing.pay.mine")}>
      {list.data?.items.length === 0 && <p>{t("staffing.pay.noSlips")}</p>}
      <ul className="plain">
        {list.data?.items.map((s) => (
          <li key={s.id}>
            <Button kind="quiet" onPress={() => setOpen(s.id)}>
              {monthName(s.month)}
            </Button>
            <span>{money(s.net)}</span>
          </li>
        ))}
      </ul>
      {open && <Slip id={open} onClose={() => setOpen(null)} />}
    </Section>
  );
}

function Slip({ id, onClose }: { id: string; onClose: () => void }) {
  const { t } = useTranslation();
  const monthName = useMonthName();
  const path = { params: { path: { slip_id: id } } };
  const slip = useHrData(["slip", id], () => send(api.GET("/me/staff/slips/{slip_id}", path)));
  const download = useAction(async () => {
    const data = await send(api.GET("/me/staff/slips/{slip_id}/file", { ...path, parseAs: "blob" }));
    saveFile(data as unknown as Blob, `salary-slip-${slip.data?.month}.pdf`);
  });
  if (!slip.data) return null;
  return (
    <Dialog title={monthName(slip.data.month)} onClose={onClose}>
      <SlipView slip={slip.data} />
      {download.error && <Notice kind="error">{download.error.message}</Notice>}
      <div className="actions">
        <Button kind="primary" isPending={download.pending} onPress={() => void download.run()}>
          {t("staffing.pay.download")}
        </Button>
        <Button onPress={onClose}>{t("common.close")}</Button>
      </div>
    </Dialog>
  );
}
