import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type ReportCard, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, Dialog, EmptyState, Form, Notice, SelectField, TextField } from "../../components";
import { useOnce } from "../fees/data";
import { EXAMS, inMarks, toMark, useMarkText } from "./data";

/** Asks for a change of something published. A second person must approve it. */
export function CorrectionForm({ card, onClose }: { card: ReportCard; onClose: () => void }) {
  const { t } = useTranslation();
  const once = useOnce();
  const markText = useMarkText();
  const { content } = card;
  const whole = content.percent !== null || content.subjects.every((s) => s.percent === null);
  const marks = content.subjects.flatMap((s) =>
    s.exams.flatMap((e) =>
      e.parts
        .filter((p) => p.state !== "missing")
        .map((p) => ({ value: `mark ${p.part_id}`, part: p, label: [s.name, e.exam_name, p.name].join(", ") })),
    ),
  );
  const areas = content.areas.map((a) => ({ value: `area ${a.area_id}`, area: a, label: a.name }));
  const options = [...marks, ...areas, ...(whole ? [{ value: "remark", label: t("exams.remarks.remark") }] : [])];
  const [what, setWhat] = useState(options[0]?.value ?? "");
  const [state, setState] = useState<"mark" | "absent" | "exempt">("mark");
  const mark = marks.find((m) => m.value === what)?.part;
  const area = areas.find((a) => a.value === what)?.area;
  const save = useAction(
    (v: Record<string, string>) => {
      const reason = v.reason ?? "";
      const body = mark
        ? { kind: "mark" as const, reason, part_id: mark.part_id, state, value: state === "mark" ? toMark(v.value ?? "") : null }
        : area
          ? { kind: "area_grade" as const, reason, area_id: area.area_id, grade: v.grade }
          : { kind: "remark" as const, reason, remark: v.remark };
      return send(api.POST("/report-cards/{report_card_id}/corrections", { params: { path: { report_card_id: card.id }, ...once }, body }));
    },
    { refresh: [EXAMS], success: t("exams.corrections.asked"), onDone: onClose },
  );
  const now = mark ? markText(mark.state, mark.obtained) : area ? area.grade : content.remark;
  return (
    <Dialog title={t("exams.corrections.askNamed", { name: content.full_name })} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <Notice>{t("exams.corrections.second")}</Notice>
        {!options.length && <EmptyState>{t("exams.cards.none")}</EmptyState>}
        <SelectField label={t("exams.corrections.what")} value={what} onChange={(e) => setWhat(e.target.value)} options={options} />
        <p>{t("exams.corrections.now", { value: now ?? t("audit.empty") })}</p>
        {mark && (
          <div className="row">
            <SelectField
              label={t("exams.sheet.presence")}
              value={state}
              onChange={(e) => setState(e.target.value as "mark")}
              options={(["mark", "absent", "exempt"] as const).map((s) => ({ value: s, label: t(`exams.states.${s}`) }))}
            />
            {state === "mark" && (
              <TextField
                name="value"
                label={t("exams.corrections.newMark", { maximum: inMarks(mark.maximum) })}
                isRequired
                inputMode="decimal"
                maxLength={7}
                validate={(v) => (v && toMark(v) === null ? t("exams.sheet.unreadable") : null)}
              />
            )}
          </div>
        )}
        {area && <SelectField name="grade" label={t("exams.corrections.newGrade")} options={card.area_grades.map((g) => ({ value: g, label: g }))} />}
        {what === "remark" && <TextField name="remark" label={t("exams.corrections.newRemark")} defaultValue={content.remark ?? ""} isRequired maxLength={500} />}
        <TextField name="reason" label={t("common.reason")} isRequired minLength={3} maxLength={500} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending} isDisabled={!options.length}>
            {t("exams.corrections.send")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
