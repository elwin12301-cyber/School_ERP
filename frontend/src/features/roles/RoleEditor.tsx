import { useQuery } from "@tanstack/react-query";
import { CheckboxGroup, Label } from "react-aria-components";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams } from "react-router";

import { api, type Role, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { usePermissions } from "../../app/permissions";
import { Button, CheckField, Form, LinkButton, Loading, Notice, Page, SelectField, TextField } from "../../components";
import { NotFound } from "../errors/NotFound";
import { useRoles } from "../users/AssignmentFields";

export function RoleEditor() {
  const { id } = useParams();
  const { can } = usePermissions();
  const roles = useRoles();
  if (roles.isPending) return <Loading />;
  const role = roles.data?.find((r) => r.id === id);
  if (id !== "new" && !role) return <NotFound />;
  if (id === "new" && !can("role.manage")) return <NotFound />;
  return <Editor key={id} role={role} />;
}

function Editor({ role }: { role?: Role }) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const navigate = useNavigate();
  const permissions = useQuery({ queryKey: ["permissions"], queryFn: () => send(api.GET("/permissions")) });
  const [chosen, setChosen] = useState<string[]>(role?.permissions ?? []);
  const readOnly = Boolean(role?.standard) || !can("role.manage");
  const save = useAction(
    (v: Record<string, string>) => {
      const body = {
        name: v.name ?? "",
        description: v.description ?? "",
        permissions: chosen,
        status: v.status === "inactive" ? ("inactive" as const) : ("active" as const),
      };
      return role
        ? send(api.PUT("/roles/{role_id}", { params: { path: { role_id: role.id } }, body }))
        : send(api.POST("/roles", { body }));
    },
    { refresh: ["roles", "users", "session"], success: t("roles.saved"), onDone: () => void navigate("/roles") },
  );
  if (permissions.isPending) return <Loading />;
  const groups = Object.groupBy(permissions.data ?? [], (p) => p.code.split(".")[0] ?? "");
  return (
    <Page title={role?.name ?? t("roles.add")}>
      {role?.standard && <Notice>{t("roles.standardNotice")}</Notice>}
      {role && !role.standard && !readOnly && <p>{t("roles.changesNow")}</p>}
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        {!readOnly && (
          <>
            <TextField name="name" label={t("roles.name")} defaultValue={role?.name} isRequired maxLength={100} />
            <TextField name="description" label={t("roles.description")} defaultValue={role?.description} maxLength={500} />
          </>
        )}
        {Object.entries(groups).map(([group, items]) => (
          <CheckboxGroup
            key={group}
            isReadOnly={readOnly}
            value={chosen.filter((c) => items?.some((p) => p.code === c))}
            onChange={(values) =>
              setChosen([...chosen.filter((c) => !items?.some((p) => p.code === c)), ...values])
            }
          >
            <Label>
              <h2>{t(`permissionGroups.${group}`)}</h2>
            </Label>
            {items?.map((p) => (
              <CheckField
                key={p.code}
                value={p.code}
                label={t(`permissions.${p.code.replace(".", "_")}`, { defaultValue: p.description })}
              />
            ))}
          </CheckboxGroup>
        ))}
        {role && !readOnly && (
          <SelectField
            name="status"
            label={t("users.status")}
            hint={t("roles.inactiveHint")}
            defaultValue={role.status}
            options={["active", "inactive"].map((s) => ({ value: s, label: t(`status.${s}`) }))}
          />
        )}
        <div className="actions">
          {!readOnly && (
            <Button type="submit" kind="primary" isPending={save.pending}>
              {t(role ? "roles.save" : "roles.add")}
            </Button>
          )}
          <LinkButton to="/roles">{t(readOnly ? "roles.back" : "common.cancel")}</LinkButton>
        </div>
      </Form>
    </Page>
  );
}
