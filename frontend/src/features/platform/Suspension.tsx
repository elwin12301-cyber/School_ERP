import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api, type PlatformOrganization, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, ConfirmDialog, Section, Status } from "../../components";

type Target = { school?: { id: string; name: string }; suspend: boolean } | null;

export function Suspension({ customer }: { customer: PlatformOrganization }) {
  const { t } = useTranslation();
  const [target, setTarget] = useState<Target>(null);
  const change = useAction(
    (at: NonNullable<Target>, reason: string) => {
      const path = { organization_id: customer.id };
      const body = { reason };
      if (at.school) {
        const params = { path: { ...path, school_id: at.school.id } };
        const url = "/platform/organizations/{organization_id}/schools/{school_id}" as const;
        return send(at.suspend ? api.POST(`${url}/suspend`, { params, body }) : api.POST(`${url}/reactivate`, { params, body }));
      }
      const url = "/platform/organizations/{organization_id}" as const;
      return send(
        at.suspend
          ? api.POST(`${url}/suspend`, { params: { path }, body })
          : api.POST(`${url}/reactivate`, { params: { path }, body }),
      );
    },
    { refresh: ["customers"], success: t("suspension.changed"), onDone: () => setTarget(null) },
  );
  const name = target?.school?.name ?? customer.name;
  const active = customer.status === "active";
  return (
    <Section title={t("suspension.title")}>
      <ul className="plain">
        {customer.schools.map((school) => (
          <li key={school.id}>
            <span>
              {school.name} <Status value={school.status} />
            </span>
            {school.status !== "inactive" && (
              <Button
                aria-label={t(school.status === "active" ? "suspension.suspendSchoolNamed" : "suspension.restoreSchoolNamed", { name: school.name })}
                onPress={() => setTarget({ school, suspend: school.status === "active" })}
              >
                {t(school.status === "active" ? "suspension.suspendSchool" : "suspension.restoreSchool")}
              </Button>
            )}
          </li>
        ))}
      </ul>
      <div>
        <Button kind={active ? "danger" : "primary"} onPress={() => setTarget({ suspend: active })}>
          {t(active ? "suspension.suspend" : "suspension.restore")}
        </Button>
      </div>
      {target && (
        <ConfirmDialog
          title={t(target.suspend ? "suspension.suspendNamed" : "suspension.restoreNamed", { name })}
          action={t(target.suspend ? "suspension.suspendAction" : "suspension.restoreAction")}
          danger={target.suspend}
          askReason
          pending={change.pending}
          error={change.error}
          onConfirm={(reason) => void change.run(target, reason)}
          onClose={() => {
            setTarget(null);
            change.clear();
          }}
        >
          {t(target.suspend ? "suspension.suspendText" : "suspension.restoreText")}
        </ConfirmDialog>
      )}
    </Section>
  );
}
