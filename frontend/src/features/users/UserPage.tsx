import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import { api, ApiError, type Assignment, send, type User } from "../../api/client";
import { useAction, useErrorText } from "../../app/actions";
import { usePermissions } from "../../app/permissions";
import { useMe } from "../../app/session";
import {
  Button, ConfirmDialog, Details, Dialog, EmptyState, Form, Loading, Notice, Page, Section, Status, TextField,
} from "../../components";
import { NotFound } from "../errors/NotFound";
import { useSchools } from "../schools/useSchools";
import { AssignmentFields, chosenAssignment } from "./AssignmentFields";
import { AssignmentList } from "./AssignmentList";
import { TemporaryPassword } from "./TemporaryPassword";

export function UserPage() {
  const { id = "" } = useParams();
  const errorText = useErrorText();
  const user = useQuery({
    queryKey: ["users", "one", id],
    queryFn: () => send(api.GET("/users/{user_id}", { params: { path: { user_id: id } } })),
  });
  if (user.isPending) return <Loading />;
  if (user.error instanceof ApiError && [403, 404, 422].includes(user.error.status)) return <NotFound />;
  if (user.isError) return <Notice kind="error">{errorText(user.error)}</Notice>;
  return <UserDetails user={user.data} />;
}

type Open = "edit" | "role" | "deactivate" | "access" | "mfa" | "revoke" | null;

function UserDetails({ user }: { user: User }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  const me = useMe();
  const { canAnywhere } = usePermissions();
  const [open, setOpen] = useState<Open>(null);
  const [removing, setRemoving] = useState<{ assignment: Assignment; place: string } | null>(null);
  const [password, setPassword] = useState<string | null>(null);
  const params = { path: { user_id: user.id } };
  const close = () => {
    setOpen(null);
    setRemoving(null);
  };
  const refresh = ["users"];
  const name = user.full_name;

  const deactivate = useAction(() => send(api.POST("/users/{user_id}/deactivate", { params })), {
    refresh, success: t("users.deactivated", { name }), onDone: close,
  });
  const reactivate = useAction(() => send(api.POST("/users/{user_id}/reactivate", { params })), {
    refresh, success: t("users.reactivated", { name }),
  });
  const resend = useAction(() => send(api.POST("/users/{user_id}/invitation", { params })), {
    success: t("users.resent", { name }),
  });
  const revoke = useAction(() => send(api.DELETE("/users/{user_id}/invitation", { params })), {
    refresh, success: t("users.revoked", { name }), onDone: close,
  });
  const access = useAction(() => send(api.POST("/users/{user_id}/reset-access", { params })), {
    refresh,
    onDone: (result) => {
      close();
      setPassword(result.temporary_password);
    },
    success: t("users.accessReset", { name }),
  });
  const mfa = useAction(
    (reason: string) => send(api.POST("/users/{user_id}/reset-mfa", { params, body: { reason } })),
    { refresh, success: t("users.mfaReset", { name }), onDone: close },
  );
  const remove = useAction(
    (assignment_id: string) =>
      send(
        api.DELETE("/users/{user_id}/assignments/{assignment_id}", {
          params: { path: { user_id: user.id, assignment_id } },
        }),
      ),
    { refresh, success: t("users.roleRemoved"), onDone: close },
  );

  const self = user.id === me.id;
  const problem = reactivate.error ?? resend.error;
  const manage = canAnywhere("user.manage") && !self;
  const reset = canAnywhere("user.reset_access") && !self && user.status !== "inactive";
  const invited = user.status === "invited" && user.email && canAnywhere("user.invite");
  const assign = canAnywhere("role.assign") && !self;
  return (
    <Page title={name}>
      {problem && <Notice kind="error">{errorText(problem)}</Notice>}
      {password && <TemporaryPassword username={user.username} password={password} />}
      {self && <Notice>{t("users.self")}</Notice>}
      <Details
        items={[
          [t("users.status"), <Status value={user.status} />],
          [t("users.username"), user.username],
          [t("users.email"), user.email ?? t("users.noEmail")],
          [t("mfa.title"), t(user.mfa_enabled ? "users.mfaOn" : "users.mfaOff")],
        ]}
      />
      <Section title={t("users.roles")}>
        {user.assignments.length ? (
          <AssignmentList
            assignments={user.assignments}
            action={
              assign
                ? (assignment, place) => (
                    <Button
                      aria-label={t("users.removeRoleNamed", { role: assignment.role_name, place })}
                      onPress={() => setRemoving({ assignment, place })}
                    >
                      {t("users.removeRole")}
                    </Button>
                  )
                : undefined
            }
          />
        ) : (
          <EmptyState>{t("users.noRolesText")}</EmptyState>
        )}
        {assign && (
          <div>
            <Button onPress={() => setOpen("role")}>{t("users.giveRole")}</Button>
          </div>
        )}
      </Section>
      {(manage || reset || invited) && (
        <Section title={t("users.manage")}>
          <div className="actions">
            {manage && <Button onPress={() => setOpen("edit")}>{t("users.edit")}</Button>}
            {invited && (
              <Button isPending={resend.pending} onPress={() => void resend.run()}>
                {t("users.resend")}
              </Button>
            )}
            {invited && <Button onPress={() => setOpen("revoke")}>{t("users.revoke")}</Button>}
            {reset && !invited && <Button onPress={() => setOpen("access")}>{t("users.resetAccess")}</Button>}
            {reset && user.mfa_enabled && (
              <Button onPress={() => setOpen("mfa")}>{t("users.resetMfa")}</Button>
            )}
            {manage && user.status !== "inactive" && !invited && (
              <Button onPress={() => setOpen("deactivate")}>{t("users.deactivate")}</Button>
            )}
            {manage && user.status === "inactive" && (
              <Button isPending={reactivate.pending} onPress={() => void reactivate.run()}>
                {t("users.reactivate")}
              </Button>
            )}
          </div>
        </Section>
      )}

      {open === "edit" && <EditDialog user={user} onClose={close} />}
      {open === "role" && <RoleDialog user={user} onClose={close} />}
      {open === "deactivate" && (
        <ConfirmDialog title={t("users.deactivateTitle", { name })} action={t("users.deactivate")} danger pending={deactivate.pending} error={deactivate.error} onConfirm={() => void deactivate.run()} onClose={close}>
          {t("users.deactivateText")}
        </ConfirmDialog>
      )}
      {open === "revoke" && (
        <ConfirmDialog title={t("users.revokeTitle", { name })} action={t("users.revoke")} danger pending={revoke.pending} error={revoke.error} onConfirm={() => void revoke.run()} onClose={close}>
          {t("users.revokeText")}
        </ConfirmDialog>
      )}
      {open === "access" && (
        <ConfirmDialog title={t("users.resetAccessTitle", { name })} action={t("users.resetAccess")} pending={access.pending} error={access.error} onConfirm={() => void access.run()} onClose={close}>
          {t(user.email ? "users.resetAccessEmail" : "users.resetAccessTemporary")}
        </ConfirmDialog>
      )}
      {open === "mfa" && (
        <ConfirmDialog title={t("users.resetMfaTitle", { name })} action={t("users.resetMfa")} askReason danger pending={mfa.pending} error={mfa.error} onConfirm={(reason) => void mfa.run(reason)} onClose={close}>
          {t("users.resetMfaText")}
        </ConfirmDialog>
      )}
      {removing && (
        <ConfirmDialog title={t("users.removeRoleTitle", { role: removing.assignment.role_name })} action={t("users.removeRole")} danger pending={remove.pending} error={remove.error} onConfirm={() => void remove.run(removing.assignment.id)} onClose={close}>
          {t("users.removeRoleText", { name, place: removing.place })}
        </ConfirmDialog>
      )}
    </Page>
  );
}

function EditDialog({ user, onClose }: { user: User; onClose: () => void }) {
  const { t } = useTranslation();
  const save = useAction(
    (v: Record<string, string>) => {
      const email = v.email?.trim() || null;
      return send(
        api.PATCH("/users/{user_id}", {
          params: { path: { user_id: user.id } },
          body: {
            full_name: v.full_name,
            username: v.username,
            ...(email === user.email ? {} : { email }),
          },
        }),
      );
    },
    { refresh: ["users"], success: t("users.saved"), onDone: onClose },
  );
  return (
    <Dialog title={t("users.edit")} onClose={onClose}>
      <Form error={save.error} onSubmit={(v) => void save.run(v)}>
        <TextField name="full_name" label={t("users.fullName")} defaultValue={user.full_name} isRequired maxLength={200} autoFocus />
        <TextField name="username" label={t("users.username")} defaultValue={user.username} isRequired minLength={3} maxLength={64} />
        <TextField name="email" type="email" label={t("users.email")} hint={t("users.changeEmailHint")} defaultValue={user.email ?? ""} />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={save.pending}>
            {t("users.save")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}

function RoleDialog({ user, onClose }: { user: User; onClose: () => void }) {
  const { t } = useTranslation();
  const me = useMe();
  const schools = useSchools().data ?? [];
  const give = useAction(
    (v: Record<string, string>) =>
      send(
        api.POST("/users/{user_id}/assignments", {
          params: { path: { user_id: user.id } },
          body: chosenAssignment(v, me, schools),
        }),
      ),
    { refresh: ["users"], success: t("users.roleGiven"), onDone: onClose },
  );
  return (
    <Dialog title={t("users.giveRoleTitle", { name: user.full_name })} onClose={onClose}>
      <Form error={give.error} onSubmit={(v) => void give.run(v)}>
        <AssignmentFields />
        <div className="actions">
          <Button type="submit" kind="primary" isPending={give.pending}>
            {t("users.giveRole")}
          </Button>
          <Button onPress={onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
