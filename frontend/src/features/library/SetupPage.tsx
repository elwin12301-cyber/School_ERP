import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type LibrarySettings, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { usePermissions } from "../../app/permissions";
import { Button, CheckField, EmptyState, Form, Section, SelectField, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { inRupees, toPaise } from "../fees/data";
import { asBase64, LIBRARY, LibraryPlace, type Place, useLibrary } from "./data";

/** Turning the library on, borrowing rules and digital items. */
export function LibrarySetupPage() {
  return (
    <LibraryPlace title="library.setup.title" code="library.manage">
      {(place) => <Setup place={place} />}
    </LibraryPlace>
  );
}

function Setup({ place }: { place: Place }) {
  const { canAnywhere } = usePermissions();
  const path = { school_id: place.schoolId };
  const settings = useLibrary(
    ["settings", place.schoolId],
    () => send(api.GET("/library/schools/{school_id}/settings", { params: { path } })),
    canAnywhere("library.manage"),
  );
  return (
    <>
      {settings.data && <General key={settings.data.version} schoolId={place.schoolId} now={settings.data} />}
      {settings.data?.enabled !== false && <Digital schoolId={place.schoolId} />}
    </>
  );
}

const KINDS = ["students", "staff"] as const;

function General({ schoolId, now }: { schoolId: string; now: LibrarySettings }) {
  const { t } = useTranslation();
  const [enabled, setEnabled] = useState(now.enabled);
  const [skip, setSkip] = useState(now.skip_holidays);
  const [head, setHead] = useState(now.fee_head_id ?? "");
  const heads = useLibrary(["heads", schoolId], () =>
    send(api.GET("/schools/{school_id}/fee-heads", { params: { path: { school_id: schoolId } } })),
  );
  const save = useAction(
    (v: Record<string, string>) => {
      const rule = (k: string) => ({
        books: Number(v[`${k}_books`]),
        days: Number(v[`${k}_days`]),
        renewals: Number(v[`${k}_renewals`]),
        fine_per_day: toPaise(v[`${k}_fine`] || "0") ?? 0,
        highest_fine: v[`${k}_highest`] ? toPaise(v[`${k}_highest`]) : null,
      });
      return send(
        api.PUT("/library/schools/{school_id}/settings", {
          params: { path: { school_id: schoolId } },
          body: {
            enabled,
            fee_head_id: head || null,
            students: rule("students"),
            staff: rule("staff"),
            skip_holidays: skip,
            hold_days: Number(v.hold_days),
            version: now.version,
          },
        }),
      );
    },
    { refresh: [LIBRARY], success: t("library.saved") },
  );
  const optional = (heads.data ?? []).filter((h) => h.applies_to === "optional" && h.status === "active");
  return (
    <Section title={t("library.setup.rules")}>
      <Form label={t("library.setup.rules")} error={save.error} onSubmit={(v) => void save.run(v)}>
        <CheckField label={t("library.setup.enabled")} isSelected={enabled} onChange={setEnabled} />
        <SelectField
          label={t("library.setup.head")}
          hint={t("library.setup.headHint")}
          name="fee_head_id"
          value={head}
          onChange={(e) => setHead(e.target.value)}
          options={[{ value: "", label: t("library.none") }, ...optional.map((h) => ({ value: h.id, label: h.name }))]}
        />
        {KINDS.map((k) => (
          <fieldset key={k}>
            <legend>{t(`library.setup.${k}`)}</legend>
            <TextField name={`${k}_books`} type="number" label={t("library.setup.books")} defaultValue={String(now[k].books)} isRequired />
            <TextField name={`${k}_days`} type="number" label={t("library.setup.days")} defaultValue={String(now[k].days)} isRequired />
            <TextField name={`${k}_renewals`} type="number" label={t("library.setup.renewals")} defaultValue={String(now[k].renewals)} isRequired />
            <TextField name={`${k}_fine`} label={t("library.setup.fine")} defaultValue={inRupees(now[k].fine_per_day)} isRequired />
            <TextField name={`${k}_highest`} label={t("library.setup.highest")} defaultValue={inRupees(now[k].highest_fine)} />
          </fieldset>
        ))}
        <CheckField label={t("library.setup.holidays")} isSelected={skip} onChange={setSkip} />
        <TextField name="hold_days" type="number" label={t("library.setup.holdDays")} defaultValue={String(now.hold_days)} isRequired />
        <Button type="submit" kind="primary" isPending={save.pending}>
          {t("common.save")}
        </Button>
      </Form>
    </Section>
  );
}

function Digital({ schoolId }: { schoolId: string }) {
  const { t } = useTranslation();
  const path = { school_id: schoolId };
  const [file, setFile] = useState<File | null>(null);
  const [staff, setStaff] = useState(true);
  const [families, setFamilies] = useState(false);
  const [may, setMay] = useState(false);
  const found = useLibrary(["digital", schoolId], () => send(api.GET("/library/schools/{school_id}/digital", { params: { path } })));
  const add = useAction(
    async (v: Record<string, string>) =>
      send(
        api.POST("/library/schools/{school_id}/digital", {
          params: { path },
          body: {
            name: v.name ?? "",
            subject: v.subject ?? "",
            link: v.link || null,
            file_name: file?.name ?? null,
            file_base64: file ? await asBase64(file) : null,
            staff,
            families,
            may_share: may,
          },
        }),
      ),
    { refresh: [LIBRARY], success: t("library.saved") },
  );
  const remove = useAction((item_id: string) => send(api.DELETE("/library/digital/{item_id}", { params: { path: { item_id } } })), {
    refresh: [LIBRARY],
  });
  return (
    <Section title={t("library.digital.title")}>
      <Loaded query={found}>
        {(list) =>
          list.items.length ? (
            <ul className="plain">
              {list.items.map((x) => (
                <li key={x.id}>
                  <strong>{x.name}</strong> <span>{x.subject}</span> {x.staff && <span>{t("library.digital.staff")}</span>}{" "}
                  {x.families && <span>{t("library.digital.families")}</span>}
                  <span className="actions">
                    <Button onPress={() => void remove.run(x.id)}>{t("library.digital.remove", { name: x.name })}</Button>
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState>{t("library.digital.none")}</EmptyState>
          )
        }
      </Loaded>
      <Form label={t("library.digital.add")} error={add.error} onSubmit={(v) => void add.run(v)}>
        <TextField name="name" label={t("library.fields.name")} isRequired />
        <TextField name="subject" label={t("library.fields.subject")} isRequired />
        <TextField name="link" label={t("library.digital.link")} hint={t("library.digital.linkHint")} />
        <label>
          {t("library.digital.file")}
          <input type="file" accept="application/pdf,image/jpeg,image/png" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        </label>
        <CheckField label={t("library.digital.staff")} isSelected={staff} onChange={setStaff} />
        <CheckField label={t("library.digital.families")} isSelected={families} onChange={setFamilies} />
        <CheckField label={t("library.digital.may")} isSelected={may} onChange={setMay} />
        <Button type="submit" isPending={add.pending}>
          {t("library.digital.add")}
        </Button>
      </Form>
    </Section>
  );
}
