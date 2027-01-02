import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type PublicSchool, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, Form, Notice, Section, TextField } from "../../components";

/** A few words instead of an application: the school calls back (FR-033). */
export function EnquiryForm({ school }: { school: PublicSchool }) {
  const { t } = useTranslation();
  const [shown, setShown] = useState(false);
  const [sent, setSent] = useState(false);
  const ask = useAction(
    (v: Record<string, string>) => {
      const body = {
        contact_name: v.contact_name ?? "",
        phone: v.phone ?? "",
        child_name: v.child_name?.trim() || null,
        notice_number: school.notice.number,
      };
      return send(api.POST("/apply/schools/{school_id}/enquiries", { params: { path: { school_id: school.school_id } }, body }));
    },
    { refresh: [], onDone: () => setSent(true) },
  );
  if (sent) {
    return (
      <Notice kind="success">
        <p role="status">{t("apply.enquiry.sent")}</p>
      </Notice>
    );
  }
  if (!shown) {
    return (
      <div>
        <Button onPress={() => setShown(true)}>{t("apply.enquiry.button")}</Button>
      </div>
    );
  }
  return (
    <Section title={t("apply.enquiry.title")}>
      <p className="prewrap">{school.notice.text}</p>
      <Form error={ask.error} label={t("apply.enquiry.title")} onSubmit={(v) => void ask.run(v)}>
        <TextField name="contact_name" label={t("admissions.enquiries.contact")} isRequired maxLength={200} autoFocus />
        <TextField name="phone" type="tel" label={t("apply.guardian.phone")} isRequired maxLength={20} />
        <TextField name="child_name" label={t("apply.child.full_name")} maxLength={200} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={ask.pending}>
            {t("apply.enquiry.send")}
          </Button>
          <Button onPress={() => setShown(false)}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Section>
  );
}
