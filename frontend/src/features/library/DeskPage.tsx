import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type LibraryBorrower, type LibraryCharge, type LibraryLoan, type LibraryReturned, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, EmptyState, Form, Notice, Section, SelectField, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { inRupees, toPaise, useMoney } from "../fees/data";
import { LIBRARY, LibraryPlace, type Place, useLibrary } from "./data";

/** The daily work of the library: lend, return, and what needs attention (stories 2 to 4). */
export function DeskPage() {
  const { canAnywhere } = usePermissions();
  const lend = canAnywhere("library.lend");
  return (
    <LibraryPlace title="library.desk.title" code={lend ? "library.lend" : "library.approve"}>
      {(place) => (
        <>
          {lend && <Returns place={place} />}
          {lend && <Lending place={place} />}
          {lend && <OutList place={place} />}
          {lend && <Queue place={place} />}
          <Fines place={place} />
        </>
      )}
    </LibraryPlace>
  );
}

const who = (b: LibraryBorrower) => ({ student_id: b.student_id, staff_id: b.staff_id });

function Returns({ place }: { place: Place }) {
  const { t } = useTranslation();
  const money = useMoney();
  const [number, setNumber] = useState("");
  const [done, setDone] = useState<LibraryReturned | null>(null);
  const give = useAction(
    () => send(api.POST("/library/campuses/{campus_id}/returns", { params: { path: { campus_id: place.campusId } }, body: { number } })),
    { refresh: [LIBRARY], onDone: (r) => (setDone(r), setNumber("")) },
  );
  return (
    <Section title={t("library.desk.return")}>
      <Form label={t("library.desk.return")} error={give.error} onSubmit={() => void give.run()}>
        <TextField label={t("library.number")} value={number} onChange={setNumber} isRequired />
        <Button type="submit" isPending={give.pending}>
          {t("library.desk.returnIt")}
        </Button>
      </Form>
      {done && (
        <Notice kind="success">
          {t("library.desk.returned", { title: done.loan.title, name: done.loan.borrower.name })}{" "}
          {done.charge && t("library.desk.fined", { amount: money(done.charge.amount) })}{" "}
          {done.held_for && t("library.desk.holdFor", { name: done.held_for.name })}
        </Notice>
      )}
    </Section>
  );
}

function Lending({ place }: { place: Place }) {
  const { t } = useTranslation();
  const [q, setQ] = useState("");
  const [text, setText] = useState("");
  const [chosen, setChosen] = useState<LibraryBorrower | null>(null);
  const found = useLibrary(
    ["borrowers", place.campusId, text],
    () => send(api.GET("/library/campuses/{campus_id}/borrowers", { params: { path: { campus_id: place.campusId }, query: { q: text } } })),
    text.length > 1,
  );
  return (
    <Section title={t("library.desk.lend")}>
      {chosen ? (
        <Borrower place={place} borrower={chosen} onClose={() => setChosen(null)} />
      ) : (
        <>
          <Form label={t("library.desk.find")} onSubmit={() => setText(q.trim())}>
            <TextField label={t("library.desk.findLabel")} hint={t("library.desk.findHint")} value={q} onChange={setQ} isRequired minLength={2} />
            <Button type="submit">{t("library.search")}</Button>
          </Form>
          {text && (
            <Loaded query={found}>
              {(list) =>
                list.items.length ? (
                  <ul className="plain">
                    {list.items.map((b) => (
                      <li key={b.student_id ?? b.staff_id}>
                        <strong>{b.name}</strong> <span>{b.detail}</span> <span>{t(b.student_id ? "library.student" : "library.staff")}</span>
                        <span className="actions">
                          <Button onPress={() => setChosen(b)}>{t("library.desk.choose", { name: b.name })}</Button>
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <EmptyState>{t("library.desk.noBorrower")}</EmptyState>
                )
              }
            </Loaded>
          )}
        </>
      )}
    </Section>
  );
}

function Borrower({ place, borrower, onClose }: { place: Place; borrower: LibraryBorrower; onClose: () => void }) {
  const { t } = useTranslation();
  const money = useMoney();
  const [number, setNumber] = useState("");
  const [reason, setReason] = useState("");
  const path = { campus_id: place.campusId };
  const card = useLibrary(["card", place.campusId, borrower.student_id ?? borrower.staff_id], () =>
    send(api.POST("/library/campuses/{campus_id}/cards", { params: { path }, body: who(borrower) })),
  );
  const lend = useAction(
    () => send(api.POST("/library/campuses/{campus_id}/loans", { params: { path }, body: { number, ...who(borrower), reason: reason || null } })),
    { refresh: [LIBRARY], success: t("library.desk.lent"), onDone: () => (setNumber(""), setReason("")) },
  );
  return (
    <>
      <h3>{borrower.name}</h3>
      <Button onPress={onClose}>{t("library.desk.another")}</Button>
      <Form label={t("library.desk.lend")} error={lend.error} onSubmit={() => void lend.run()}>
        <TextField label={t("library.number")} value={number} onChange={setNumber} isRequired />
        {lend.error?.code === "limit_reached" && <TextField label={t("library.desk.anyway")} value={reason} onChange={setReason} isRequired minLength={3} />}
        <Button type="submit" kind="primary" isPending={lend.pending}>
          {t("library.desk.lendIt")}
        </Button>
      </Form>
      <Loaded query={card}>
        {(now) => (
          <>
            <p>{t("library.desk.has", { count: now.loans.length, limit: now.limit })}</p>
            <ul className="plain">
              {now.loans.map((loan) => (
                <Loan key={loan.id} loan={loan} />
              ))}
            </ul>
            {now.charges.map((c) => (
              <p key={c.id}>{t("library.desk.owes", { title: c.title, amount: money(c.amount) })}</p>
            ))}
          </>
        )}
      </Loaded>
    </>
  );
}

function Loan({ loan, named }: { loan: LibraryLoan; named?: boolean }) {
  const { t } = useTranslation();
  const dates = useDates();
  const [more, setMore] = useState(false);
  const [kind, setKind] = useState("lost");
  const path = { loan_id: loan.id };
  const renew = useAction(() => send(api.POST("/library/loans/{loan_id}/renewals", { params: { path }, body: { version: loan.version } })), {
    refresh: [LIBRARY],
    success: t("library.desk.renewed"),
  });
  const problem = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/library/loans/{loan_id}/problem", {
          params: { path },
          body: { kind: kind as "lost", amount: v.amount ? toPaise(v.amount) : null, reason: v.reason ?? "", version: loan.version },
        }),
      ),
    { refresh: [LIBRARY], success: t("library.saved") },
  );
  const change = useAction(
    (v: Record<string, string>) =>
      send(api.PUT("/library/loans/{loan_id}", { params: { path }, body: { due_on: v.due_on ?? "", reason: v.why ?? "", version: loan.version } })),
    { refresh: [LIBRARY], success: t("library.saved") },
  );
  return (
    <li>
      <strong>{loan.title}</strong> <span>{loan.number}</span> {named && <span>{loan.borrower.name}</span>}{" "}
      <span>{t(loan.overdue ? "library.desk.overdueSince" : "library.desk.due", { date: dates.date(loan.due_on) })}</span>
      <span className="actions">
        <Button isPending={renew.pending} onPress={() => void renew.run()}>
          {t("library.desk.renew", { number: loan.number })}
        </Button>
        <Button aria-expanded={more} onPress={() => setMore(!more)}>
          {t("library.desk.more", { number: loan.number })}
        </Button>
      </span>
      {renew.error && <Notice kind="error">{renew.error.message}</Notice>}
      {more && (
        <>
          <Form label={t("library.desk.problem")} error={problem.error} onSubmit={(v) => void problem.run(v)}>
            <SelectField
              label={t("library.desk.problem")}
              value={kind}
              onChange={(e) => setKind(e.target.value)}
              options={["lost", "damaged"].map((k) => ({ value: k, label: t(`library.kinds.${k}`) }))}
            />
            <TextField name="amount" label={t("library.desk.amount")} hint={t("library.desk.amountHint")} defaultValue={inRupees(null)} />
            <TextField name="reason" label={t("common.reason")} isRequired minLength={3} />
            <Button type="submit" kind="danger" isPending={problem.pending}>
              {t("library.desk.record")}
            </Button>
          </Form>
          <Form label={t("library.desk.changeDate")} error={change.error} onSubmit={(v) => void change.run(v)}>
            <TextField name="due_on" type="date" label={t("library.desk.newDate")} defaultValue={loan.due_on} isRequired />
            <TextField name="why" label={t("library.desk.why")} isRequired minLength={3} />
            <Button type="submit" isPending={change.pending}>
              {t("library.desk.changeDate")}
            </Button>
          </Form>
        </>
      )}
    </li>
  );
}

function OutList({ place }: { place: Place }) {
  const { t } = useTranslation();
  const [show, setShow] = useState<"overdue" | "left" | "out">("overdue");
  const found = useLibrary(["loans", place.campusId, show], () =>
    send(api.GET("/library/campuses/{campus_id}/loans", { params: { path: { campus_id: place.campusId }, query: { show } } })),
  );
  return (
    <Section title={t("library.desk.onLoan")}>
      <SelectField
        label={t("library.desk.show")}
        value={show}
        onChange={(e) => setShow(e.target.value as "out")}
        options={(["overdue", "left", "out"] as const).map((v) => ({ value: v, label: t(`library.show.${v}`) }))}
      />
      <Loaded query={found}>
        {(list) =>
          list.items.length ? (
            <ul className="plain">
              {list.items.map((loan) => (
                <Loan key={loan.id} loan={loan} named />
              ))}
            </ul>
          ) : (
            <EmptyState>{t("library.desk.none")}</EmptyState>
          )
        }
      </Loaded>
    </Section>
  );
}

function Queue({ place }: { place: Place }) {
  const { t } = useTranslation();
  const dates = useDates();
  const found = useLibrary(["reservations", place.campusId], () =>
    send(api.GET("/library/campuses/{campus_id}/reservations", { params: { path: { campus_id: place.campusId } } })),
  );
  const cancel = useAction(
    (id: string) => send(api.DELETE("/library/reservations/{reservation_id}", { params: { path: { reservation_id: id } } })),
    { refresh: [LIBRARY], success: t("library.saved") },
  );
  return (
    <Section title={t("library.desk.reserved")}>
      {cancel.error && <Notice kind="error">{cancel.error.message}</Notice>}
      <Loaded query={found}>
        {(list) =>
          list.items.length ? (
            <ul className="plain">
              {list.items.map((r) => (
                <li key={r.id}>
                  <strong>{r.title}</strong> <span>{r.borrower.name}</span>{" "}
                  <span>
                    {r.state === "ready"
                      ? t("library.desk.held", { number: r.number, date: r.held_until ? dates.date(r.held_until) : "" })
                      : t("library.desk.waiting")}
                  </span>
                  <span className="actions">
                    <Button onPress={() => void cancel.run(r.id)}>{t("library.desk.cancel", { name: r.borrower.name, title: r.title })}</Button>
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState>{t("library.desk.noReserved")}</EmptyState>
          )
        }
      </Loaded>
    </Section>
  );
}

function Fines({ place }: { place: Place }) {
  const { t } = useTranslation();
  const found = useLibrary(["charges", place.campusId], () =>
    send(api.GET("/library/campuses/{campus_id}/charges", { params: { path: { campus_id: place.campusId } } })),
  );
  return (
    <Section title={t("library.desk.fines")}>
      <Loaded query={found}>
        {(list) =>
          list.items.length ? (
            <ul className="plain">
              {list.items.map((c) => (
                <Fine key={`${c.id}-${c.version}`} charge={c} />
              ))}
            </ul>
          ) : (
            <EmptyState>{t("library.desk.noFines")}</EmptyState>
          )
        }
      </Loaded>
    </Section>
  );
}

function Fine({ charge }: { charge: LibraryCharge }) {
  const { t } = useTranslation();
  const money = useMoney();
  const { canAnywhere } = usePermissions();
  const [waiving, setWaiving] = useState(false);
  const path = { charge_id: charge.id };
  const act = useAction(
    (action: "charge" | "paid" | "waive", reason?: string) =>
      send(api.POST("/library/charges/{charge_id}/actions", { params: { path }, body: { action, reason: reason ?? null, version: charge.version } })),
    { refresh: [LIBRARY], success: t("library.saved") },
  );
  const decide = useAction(
    (approve: boolean) => send(api.POST("/library/charges/{charge_id}/decision", { params: { path }, body: { approve, version: charge.version } })),
    { refresh: [LIBRARY], success: t("library.saved") },
  );
  const lend = canAnywhere("library.lend");
  const staff = Boolean(charge.borrower.staff_id);
  const name = charge.borrower.name;
  const error = act.error ?? decide.error;
  return (
    <li>
      <strong>{name}</strong> <span>{charge.title}</span> <span>{t(`library.kinds.${charge.kind}`)}</span> <span>{money(charge.amount)}</span>{" "}
      <span>{t(`library.states.${charge.state}`)}</span>
      <span className="actions">
        {lend && !staff && charge.state === "open" && <Button onPress={() => void act.run("charge")}>{t("library.desk.addToFees", { name })}</Button>}
        {lend && staff && charge.state === "open" && <Button onPress={() => void act.run("paid")}>{t("library.desk.markPaid", { name })}</Button>}
        {lend && (charge.state === "charged" || (staff && charge.state === "open")) && (
          <Button aria-expanded={waiving} onPress={() => setWaiving(!waiving)}>
            {t("library.desk.waive", { name })}
          </Button>
        )}
        {staff && charge.state === "waiting" && canAnywhere("library.approve") && (
          <>
            <Button onPress={() => void decide.run(true)}>{t("library.desk.approve", { name })}</Button>
            <Button onPress={() => void decide.run(false)}>{t("library.desk.refuse", { name })}</Button>
          </>
        )}
      </span>
      {!staff && charge.state === "waiting" && <p className="hint">{t("library.desk.approveInFees")}</p>}
      {waiving && (
        <Form label={t("library.desk.waive", { name })} onSubmit={(v) => void act.run("waive", v.reason)}>
          <TextField name="reason" label={t("common.reason")} isRequired minLength={3} />
          <Button type="submit">{t("library.desk.ask")}</Button>
        </Form>
      )}
      {error && <Notice kind="error">{error.message}</Notice>}
    </li>
  );
}
