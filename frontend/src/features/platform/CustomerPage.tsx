import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import { api, ApiError, type PlatformOrganization, send } from "../../api/client";
import { useAction, useErrorText } from "../../app/actions";
import { useDates } from "../../app/dates";
import { usePermissions } from "../../app/permissions";
import { Button, ConfirmDialog, Details, Loading, Notice, Page, Section, Status } from "../../components";
import { NotFound } from "../errors/NotFound";
import { customerHost } from "./OnboardPage";
import { Suspension } from "./Suspension";

export function CustomerPage() {
  const { id = "" } = useParams();
  const errorText = useErrorText();
  const customer = useQuery({
    queryKey: ["customers", "one", id],
    queryFn: () =>
      send(
        api.GET("/platform/organizations/{organization_id}", {
          params: { path: { organization_id: id } },
        }),
      ),
  });
  if (customer.isPending) return <Loading />;
  if (customer.error instanceof ApiError && [404, 422].includes(customer.error.status)) return <NotFound />;
  if (customer.isError) return <Notice kind="error">{errorText(customer.error)}</Notice>;
  return <CustomerDetails customer={customer.data} />;
}

function CustomerDetails({ customer }: { customer: PlatformOrganization }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const dates = useDates();
  const { can } = usePermissions();
  const [resetting, setResetting] = useState<PlatformOrganization["administrators"][number] | null>(null);
  const path = { organization_id: customer.id };
  const resend = useAction(
    () => send(api.POST("/platform/organizations/{organization_id}/invitation", { params: { path } })),
    { success: t("platform.resent") },
  );
  const reset = useAction(
    (user_id: string, reason: string) =>
      send(
        api.POST("/platform/organizations/{organization_id}/users/{user_id}/reset-mfa", {
          params: { path: { ...path, user_id } },
          body: { reason },
        }),
      ),
    { success: t("platform.mfaReset"), onDone: () => setResetting(null) },
  );
  const active = customer.administrators.filter((a) => a.status === "active");
  return (
    <Page title={customer.name}>
      {resend.error && <Notice kind="error">{errorText(resend.error)}</Notice>}
      <Details
        items={[
          [t("users.status"), <Status value={customer.status} />],
          ...(customer.status_reason
            ? [[t("common.reason"), customer.status_reason] as [string, string]]
            : []),
          [t("platform.address"), <span dir="ltr">{customerHost(customer.slug)}</span>],
          [t("platform.since"), dates.day(customer.created_at)],
        ]}
      />
      <Section title={t("platform.administrators")}>
        <ul className="plain">
          {customer.administrators.map((a) => (
            <li key={a.id}>
              <span>
                {a.full_name} <Status value={a.status} />
                <span className="hint">{a.email}</span>
              </span>
              {a.status === "active" && active.length === 1 && can("platform.reset_access") && (
                <Button
                  aria-label={t("platform.resetMfaNamed", { name: a.full_name })}
                  onPress={() => setResetting(a)}
                >
                  {t("users.resetMfa")}
                </Button>
              )}
            </li>
          ))}
        </ul>
        {active.length === 0 && (
          <div>
            <Button isPending={resend.pending} onPress={() => void resend.run()}>
              {t("users.resend")}
            </Button>
          </div>
        )}
      </Section>
      <Suspension customer={customer} />
      {resetting && (
        <ConfirmDialog
          title={t("users.resetMfaTitle", { name: resetting.full_name })}
          action={t("users.resetMfa")}
          askReason
          danger
          pending={reset.pending}
          error={reset.error}
          onConfirm={(reason) => void reset.run(resetting.id, reason)}
          onClose={() => setResetting(null)}
        >
          {t("platform.resetMfaText")}
        </ConfirmDialog>
      )}
    </Page>
  );
}
