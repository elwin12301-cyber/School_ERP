import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type MyApplication, type PublicSchool, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { useOrganizationContext } from "../../app/session";
import { Button, CheckField, Copyable, EmptyState, Form, Notice, Page, Section, SelectField, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { useMoney } from "../fees/data";
import { ChildFields, childValues } from "./ChildFields";
import { useAge } from "./data";
import { MyApplicationView } from "./MyApplicationView";

type View = { kind: "home" } | { kind: "sent"; number: string; code: string } | { kind: "mine"; now: MyApplication };

/** The school's public admission page. A family needs no account (research R1). */
export function ApplyPage() {
  const { t } = useTranslation();
  const organization = useOrganizationContext().data;
  const [view, setView] = useState<View>({ kind: "home" });
  const schools = useQuery({ queryKey: ["apply", "schools"], queryFn: () => send(api.GET("/apply/schools")) });
  // After a reload, a family that is still signed in sees its application again.
  const mine = useQuery({ queryKey: ["apply", "mine"], queryFn: () => send(api.GET("/apply/application")), retry: false });
  const [left, setLeft] = useState(false);
  const signedIn = view.kind === "mine" ? view.now : view.kind === "home" && !left ? mine.data : undefined;
  return (
    <div className="apply">
      <a className="skip" href="#content">
        {t("nav.skip")}
      </a>
      <header className="apply-board">
        <p className="entry-name">{organization?.name}</p>
      </header>
      <main id="content" className="sheet apply-sheet">
        {signedIn ? (
          <MyApplicationView
            now={signedIn}
            onChange={(now) => setView({ kind: "mine", now })}
            onLeave={() => {
              setLeft(true);
              setView({ kind: "home" });
            }}
          />
        ) : view.kind === "sent" ? (
          <Sent number={view.number} code={view.code} onOpen={(now) => setView({ kind: "mine", now })} />
        ) : (
          <Page title={t("apply.title")}>
            <Loaded query={schools}>
              {(list) => (
                <>
                  <ComeBack onOpen={(now) => setView({ kind: "mine", now })} />
                  <Apply schools={list} onSent={(number, code) => setView({ kind: "sent", number, code })} />
                </>
              )}
            </Loaded>
          </Page>
        )}
      </main>
    </div>
  );
}

function useOpen(onOpen: (now: MyApplication) => void) {
  return useAction((number: string, code: string) => send(api.POST("/apply/open", { body: { number, code } })), { onDone: onOpen });
}

function ComeBack({ onOpen }: { onOpen: (now: MyApplication) => void }) {
  const { t } = useTranslation();
  const [shown, setShown] = useState(false);
  const open = useOpen(onOpen);
  if (!shown) {
    return (
      <div>
        <Button onPress={() => setShown(true)}>{t("apply.comeBack.button")}</Button>
      </div>
    );
  }
  return (
    <Section title={t("apply.comeBack.title")}>
      <Form error={open.error} label={t("apply.comeBack.title")} onSubmit={(v) => void open.run((v.number ?? "").trim(), (v.code ?? "").trim())}>
        <TextField name="number" label={t("apply.number")} isRequired maxLength={20} autoFocus />
        <TextField name="code" label={t("apply.code")} isRequired minLength={12} maxLength={20} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={open.pending}>
            {t("apply.comeBack.open")}
          </Button>
          <Button onPress={() => setShown(false)}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Section>
  );
}

function Sent({ number, code, onOpen }: { number: string; code: string; onOpen: (now: MyApplication) => void }) {
  const { t } = useTranslation();
  const open = useOpen(onOpen);
  return (
    <Page title={t("apply.sent.title")}>
      <Notice kind="success">
        <p>{t("apply.sent.keep")}</p>
      </Notice>
      <div className="field">
        <span>{t("apply.number")}</span>
        <Copyable value={number} label={t("apply.number")} />
      </div>
      <div className="field">
        <span>{t("apply.code")}</span>
        <Copyable value={code} label={t("apply.code")} />
      </div>
      {open.error && <Notice kind="error">{open.error.message}</Notice>}
      <div className="actions">
        <Button onPress={() => window.print()}>{t("apply.sent.print")}</Button>
        <Button kind="primary" isPending={open.pending} onPress={() => void open.run(number, code)}>
          {t("apply.sent.next")}
        </Button>
      </div>
    </Page>
  );
}

function Apply({ schools, onSent }: { schools: PublicSchool[]; onSent: (number: string, code: string) => void }) {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const age = useAge();
  const [schoolId, setSchoolId] = useState("");
  const school = schools.find((s) => s.school_id === schoolId) ?? schools[0];
  const classes = (school?.rounds ?? []).flatMap((r) => r.classes.map((c) => ({ ...c, round: r })));
  const [classId, setClassId] = useState("");
  const chosen = classes.find((c) => c.round_class_id === classId) ?? classes[0];
  const [parent, setParent] = useState(false);
  // One key for one filled form, so that sending it twice gives one application.
  const [key] = useState(() => crypto.randomUUID());
  const apply = useAction(
    async (v: Record<string, string>) => {
      const body = {
        ...childValues(v),
        round_class_id: chosen?.round_class_id ?? "",
        notice_number: school?.notice.number ?? 0,
        is_parent: true as const,
      };
      const params = { path: { school_id: school?.school_id ?? "" }, header: { "Idempotency-Key": key } };
      return send(api.POST("/apply/schools/{school_id}/applications", { params, body }));
    },
    { onDone: (answer) => onSent(answer.number, answer.code) },
  );
  if (!school || !chosen) return <EmptyState>{t("apply.closed")}</EmptyState>;
  const ages = [
    chosen.min_age_months === null ? null : t("apply.ask.minAge", { age: age(chosen.min_age_months ?? 0) }),
    chosen.max_age_months === null ? null : t("apply.ask.maxAge", { age: age(chosen.max_age_months ?? 0) }),
  ].filter(Boolean);
  return (
    <Section title={t("apply.form")}>
      {schools.length > 1 && (
        <SelectField
          label={t("apply.school")}
          value={school.school_id}
          onChange={(e) => setSchoolId(e.target.value)}
          options={schools.map((s) => ({ value: s.school_id, label: s.name }))}
        />
      )}
      <SelectField
        label={t("apply.class")}
        value={chosen.round_class_id}
        onChange={(e) => setClassId(e.target.value)}
        options={classes.map((c) => ({ value: c.round_class_id, label: t("apply.classOf", { name: c.class_name, campus: c.round.campus_name, year: c.round.year_name }) }))}
      />
      <ul>
        <li>{t("apply.ask.until", { date: dates.date(chosen.round.closes_on) })}</li>
        {ages.length > 0 && <li>{t("apply.ask.age", { ages: ages.join(", "), date: dates.date(chosen.reference_date ?? "") })}</li>}
        {chosen.previous_class && <li>{t("apply.ask.previous", { name: chosen.previous_class })}</li>}
        {chosen.documents.length > 0 && (
          <li>{t("apply.ask.documents", { list: chosen.documents.map((d) => t(`admissions.documents.${d}`)).join(", ") })}</li>
        )}
        {chosen.application_fee && <li>{t("apply.ask.applicationFee", { amount: money(chosen.application_fee) })}</li>}
        {chosen.admission_fee && <li>{t("apply.ask.admissionFee", { amount: money(chosen.admission_fee) })}</li>}
      </ul>
      <h3>{t("apply.privacy")}</h3>
      <p className="prewrap">{school.notice.text}</p>
      <Form error={apply.error} label={t("apply.form")} onSubmit={(v) => void apply.run(v)}>
        <CheckField label={t("apply.parent")} isSelected={parent} onChange={setParent} />
        {parent && (
          <>
            <ChildFields key={school.school_id} socialCategory={chosen.social_category} />
            <div className="actions">
              <Button type="submit" kind="primary" isPending={apply.pending}>
                {t("apply.send")}
              </Button>
            </div>
          </>
        )}
      </Form>
    </Section>
  );
}
