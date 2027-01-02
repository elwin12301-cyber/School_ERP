import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type FamilyChild, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { useDates } from "../../app/dates";
import { Button, EmptyState, Form, Notice, Section, TextField } from "../../components";
import { Loaded } from "../academics/data";
import { useMoney } from "../fees/data";
import { ChildPage, FAMILY, useFamilyData, WithChild } from "./data";

/** A child's books, reservations, fines and the items families may read (stories 4 and 5). */
export function FamilyLibraryPage() {
  return <WithChild>{(child) => <Library child={child} />}</WithChild>;
}

function Library({ child }: { child: FamilyChild }) {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  const path = { student_id: child.student_id };
  const [q, setQ] = useState("");
  const [text, setText] = useState<string | null>(null);
  const found = useFamilyData(["library", child.student_id], () => send(api.GET("/family/children/{student_id}/library", { params: { path } })));
  const titles = useFamilyData(
    ["library-titles", child.student_id, text],
    () => send(api.GET("/family/children/{student_id}/library/titles", { params: { path, query: { q: text || undefined } } })),
    text !== null,
  );
  const reserve = useAction(
    (title_id: string) => send(api.POST("/family/children/{student_id}/library/reservations", { params: { path }, body: { title_id } })),
    { refresh: [FAMILY], success: t("family.library.reserved") },
  );
  const cancel = useAction(
    (reservation_id: string) =>
      send(api.DELETE("/family/children/{student_id}/library/reservations/{reservation_id}", { params: { path: { ...path, reservation_id } } })),
    { refresh: [FAMILY] },
  );
  return (
    <ChildPage child={child} title={t("family.library.title")}>
      <Loaded query={found}>
        {(now) => (
          <>
            <Section title={t("family.library.books")}>
              {now.loans.length ? (
                <ul className="lines">
                  {now.loans.map((x) => (
                    <li key={`${x.title}-${x.lent_on}`}>
                      <strong>{x.title}</strong>{" "}
                      <span>
                        {x.returned_on
                          ? t("library.mine.returned", { date: dates.date(x.returned_on) })
                          : t(x.overdue ? "library.desk.overdueSince" : "library.desk.due", { date: dates.date(x.due_on) })}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState>{t("family.library.none")}</EmptyState>
              )}
              {now.charges.map((c) => (
                <p key={`${c.title}-${c.kind}-${c.amount}`}>
                  {c.title}: {t(`library.kinds.${c.kind}`)}, {money(c.amount)}, {t(`library.states.${c.state}`)}
                </p>
              ))}
              {now.reservations.map((r) => (
                <p key={r.id}>
                  {r.state === "ready" && r.held_until
                    ? t("family.library.ready", { title: r.title, date: dates.date(r.held_until) })
                    : t("family.library.waiting", { title: r.title })}{" "}
                  <Button onPress={() => void cancel.run(r.id)}>{t("family.library.cancel", { title: r.title })}</Button>
                </p>
              ))}
            </Section>
            <Section title={t("family.library.find")}>
              <Form label={t("family.library.find")} onSubmit={() => setText(q)}>
                <TextField type="search" label={t("library.catalogue.find")} value={q} onChange={setQ} />
                <Button type="submit">{t("library.search")}</Button>
              </Form>
              {reserve.error && <Notice kind="error">{reserve.error.message}</Notice>}
              {text !== null && (
                <Loaded query={titles}>
                  {(list) =>
                    list.items.length ? (
                      <ul className="lines">
                        {list.items.map((x) => (
                          <li key={x.id}>
                            <strong>{x.name}</strong> <span>{x.authors}</span>{" "}
                            <span>{x.free ? t("family.library.onShelf") : t("family.library.allOut")}</span>
                            {!x.free && (
                              <span className="actions">
                                <Button onPress={() => void reserve.run(x.id)}>{t("family.library.reserve", { title: x.name })}</Button>
                              </span>
                            )}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <EmptyState>{t("library.catalogue.none")}</EmptyState>
                    )
                  }
                </Loaded>
              )}
            </Section>
            {now.digital.length > 0 && (
              <Section title={t("library.digital.title")}>
                <ul className="lines">
                  {now.digital.map((x) => (
                    <li key={x.id}>
                      <a href={x.link ?? `/api/v1/family/children/${child.student_id}/library/digital/${x.id}/file`} target="_blank" rel="noreferrer">
                        {x.name}
                      </a>{" "}
                      <span>{x.subject}</span>
                    </li>
                  ))}
                </ul>
              </Section>
            )}
          </>
        )}
      </Loaded>
    </ChildPage>
  );
}
