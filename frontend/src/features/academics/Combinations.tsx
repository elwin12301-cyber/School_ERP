import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type AcademicYear, api, type Combination, send, type YearClass } from "../../api/client";
import { useAction } from "../../app/actions";
import {
  Button,
  ChangedNotice,
  CheckField,
  Dialog,
  FieldGroup,
  Form,
  Section,
  Status,
  TextField,
} from "../../components";
import { ACADEMICS, useSeenVersion } from "./data";

type Props = { year: AcademicYear; item: YearClass; manages: boolean };

export function Combinations({ year, item, manages }: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState<string | null>(null);
  const close = () => setOpen(null);
  const chosen = item.combinations.find((c) => c.id === open);
  // Most classes have none, so the section appears only where it can be used.
  if (!item.combinations.length && !(manages && item.subjects.length)) return null;
  return (
    <Section title={t("academics.combinations")}>
      {item.combinations.length ? (
        <ul className="plain">
          {item.combinations.map((c) => (
            <li key={c.id}>
              <span>
                {c.name} {c.status === "inactive" && <Status value="inactive" />}
                <span className="hint">{subjectNames(item, c)}</span>
              </span>
              {manages && (
                <Button aria-label={t("academics.editNamed", { name: c.name })} onPress={() => setOpen(c.id)}>
                  {t("common.edit")}
                </Button>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p className="muted">{t("academics.combinationsHint")}</p>
      )}
      {manages && item.subjects.length > 0 && (
        <div>
          <Button onPress={() => setOpen("new")}>{t("academics.addCombination")}</Button>
        </div>
      )}
      {(open === "new" || chosen) && <CombinationForm key={open} year={year} item={item} combination={chosen} onClose={close} />}
    </Section>
  );
}

const subjectNames = (item: YearClass, combination: Combination) =>
  item.subjects
    .filter((s) => combination.class_subject_ids.includes(s.id))
    .map((s) => s.name)
    .join(", ");

type FormProps = { year: AcademicYear; item: YearClass; combination?: Combination; onClose: () => void };

function CombinationForm({ year, item, combination, onClose }: FormProps) {
  const { t } = useTranslation();
  const params = { path: { combination_id: combination?.id ?? "" } };
  const options = { refresh: [ACADEMICS], success: t("academics.combinationSaved"), onDone: onClose };
  const save = useAction(async (v: Record<string, string>, version: number) => {
    const body = {
      name: v.name ?? "",
      class_subject_ids: item.subjects.map((s) => s.id).filter((id) => `pick.${id}` in v),
    };
    if (combination) {
      await send(api.PATCH("/combinations/{combination_id}", { params, body: { ...body, version } }));
      return;
    }
    await send(
      api.POST("/academic-years/{year_id}/classes/{class_id}/combinations", {
        params: { path: { year_id: year.id, class_id: item.class_id } },
        body,
      }),
    );
  }, options);
  const status = useAction(async (value: "active" | "inactive", version: number) => {
    await send(api.PATCH("/combinations/{combination_id}", { params, body: { status: value, version } }));
  }, options);
  const remove = useAction(() => send(api.DELETE("/combinations/{combination_id}", { params })), {
    ...options,
    success: t("academics.combinationDeleted"),
  });
  const error = save.error ?? status.error ?? remove.error;
  const version = useSeenVersion(combination?.version ?? 0, error);
  const other = combination?.status === "active" ? "inactive" : "active";
  return (
    <Dialog title={t(combination ? "academics.editCombination" : "academics.addCombination")} onClose={onClose}>
      {combination && (
        <ChangedNotice
          error={error}
          refresh={ACADEMICS}
          items={[
            [t("academics.combinationName"), combination.name],
            [t("academics.subjects"), subjectNames(item, combination)],
            [t("users.status"), <Status value={combination.status} />],
          ]}
        />
      )}
      <Form error={error} onSubmit={(v) => void save.run(v, version)}>
        <TextField
          name="name"
          label={t("academics.combinationName")}
          hint={t("academics.combinationNameHint")}
          defaultValue={combination?.name}
          isRequired
          maxLength={200}
          autoFocus
        />
        <FieldGroup legend={t("academics.subjects")} errorName="class_subject_ids">
          {item.subjects.map((s) => (
            <CheckField
              key={s.id}
              name={`pick.${s.id}`}
              value="yes"
              label={s.name}
              defaultSelected={combination?.class_subject_ids.includes(s.id)}
            />
          ))}
        </FieldGroup>
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("academics.saveCombination")}
          </Button>
          {combination && (
            <>
              <Button isPending={status.pending} onPress={() => void status.run(other, version)}>
                {t(other === "inactive" ? "academics.deactivate" : "academics.activate")}
              </Button>
              <Button kind="quiet" isPending={remove.pending} onPress={() => void remove.run()}>
                {t("academics.deleteCombination")}
              </Button>
            </>
          )}
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
