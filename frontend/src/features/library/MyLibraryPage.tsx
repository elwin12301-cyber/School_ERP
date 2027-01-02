import { useTranslation } from "react-i18next";

import { api, send } from "../../api/client";
import { useDates } from "../../app/dates";
import { EmptyState, Page, Section } from "../../components";
import { Loaded } from "../academics/data";
import { useMoney } from "../fees/data";
import { useLibrary } from "./data";

export const useMyLibrary = (enabled: boolean) => useLibrary(["mine"], () => send(api.GET("/me/library")), enabled);

/** A member of staff's own books, fines and digital items. */
export function MyLibraryPage() {
  const { t } = useTranslation();
  const dates = useDates();
  const money = useMoney();
  return (
    <Page title={t("library.mine.title")}>
      <Loaded query={useMyLibrary(true)}>
        {(mine) => (
          <>
            <Section title={t("library.mine.books")}>
              {mine.loans.length ? (
                <ul className="lines">
                  {mine.loans.map((x) => (
                    <li key={x.id}>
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
                <EmptyState>{t("library.mine.noBooks")}</EmptyState>
              )}
              {mine.charges.map((c) => (
                <p key={c.id}>
                  {c.title}: {money(c.amount)}, {t(`library.states.${c.state}`)}
                </p>
              ))}
            </Section>
            {mine.digital.length > 0 && (
              <Section title={t("library.digital.title")}>
                <ul className="lines">
                  {mine.digital.map((x) => (
                    <li key={x.id}>
                      <a href={x.link ?? `/api/v1/me/library/digital/${x.id}/file`} target="_blank" rel="noreferrer">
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
    </Page>
  );
}
