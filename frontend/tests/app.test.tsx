import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";

import { App } from "../src/app/App";
import { queryClient } from "../src/app/session";

type Reply = [status: number, body?: unknown];
type Handler = Reply | ((body: unknown) => Reply);
const context = { name: "Example Trust", logo_url: null, default_language: "en", google_enabled: false };
const me = {
  id: "1", full_name: "Asha Rao", username: "asha", email: "a@example.com", email_verified: true,
  language: null, has_password: true, google_linked: false, mfa_enabled: false, mfa_required: false,
  assignments: [], permissions: [] as object[],
};
const refused = (code: string, fields = {}) => ({ code, message: `Message for ${code}`, request_id: "r", fields });

let calls: string[] = [];
function server(handlers: Record<string, Handler>) {
  calls = [];
  vi.stubGlobal("fetch", async (request: Request) => {
    const key = `${request.method} ${new URL(request.url).pathname.replace("/api/v1", "")}`;
    calls.push(key);
    const text = await request.text();
    const handler = handlers[key] ?? [404, refused("not_found")];
    const [status, body] = typeof handler === "function" ? handler(text ? JSON.parse(text) : null) : handler;
    return new Response(body === undefined ? null : JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  });
}

function open(path: string) {
  window.history.pushState({}, "", path);
  render(<App />);
}

beforeEach(() => queryClient.clear());

test("signing in, then the required code, then the application", async () => {
  let stage = "out";
  server({
    "GET /auth/context": [200, context],
    "GET /me": () => {
      if (stage === "out") return [401, refused("not_signed_in")];
      if (stage === "code") return [403, refused("sign_in_incomplete", { step: "verify_mfa" })];
      return [200, me];
    },
    "POST /auth/sign-in": (body) => {
      expect(body).toEqual({ identifier: "asha", password: "secret words" });
      stage = "code";
      return [200, { stage: "mfa_required", required_steps: ["verify_mfa"] }];
    },
    "POST /auth/mfa/verify": () => {
      stage = "in";
      return [200, { stage: "full", required_steps: [] }];
    },
  });
  open("/");
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText("Username or email address"), "asha");
  await user.type(screen.getByLabelText("Password"), "secret words{Enter}");
  await user.type(await screen.findByLabelText("Authenticator or recovery code"), "123456{Enter}");
  expect(await screen.findByRole("heading", { name: "Hello, Asha Rao" })).toBeTruthy();
  expect(screen.getByText(/You have no role yet/)).toBeTruthy();
});

test("a refused password shows the server's message", async () => {
  server({
    "GET /auth/context": [200, context],
    "GET /me": [401, refused("not_signed_in")],
    "POST /auth/sign-in": [401, refused("invalid_credentials")],
  });
  open("/");
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText("Username or email address"), "asha");
  await user.type(screen.getByLabelText("Password"), "wrong{Enter}");
  expect((await screen.findByRole("alert")).textContent).toBe("Message for invalid_credentials");
});

test("navigation shows only permitted pages, and others look missing", async () => {
  const permissions = [{ code: "user.view", scope_type: "school", school_id: "s", campus_id: null }];
  server({ "GET /auth/context": [200, context], "GET /me": [200, { ...me, permissions }] });
  open("/roles");
  expect(await screen.findByRole("heading", { name: "Page not found" })).toBeTruthy();
  const links = screen.getAllByRole("link").map((l) => l.textContent);
  expect(links).toContain("Staff");
  expect(links).not.toContain("Roles");
  expect(calls).not.toContain("GET /roles");
});

test("a suspended organization sees only the notice", async () => {
  server({ "GET /auth/context": [403, refused("organization_suspended")] });
  open("/");
  expect(await screen.findByRole("heading", { name: "Access is suspended" })).toBeTruthy();
  expect(screen.queryByLabelText("Password")).toBeNull();
});

test("a sensitive change asks for the password, then continues by itself", async () => {
  let confirmed = false;
  server({
    "GET /auth/context": [200, context],
    "GET /me": [200, me],
    "GET /me/sessions": [200, []],
    "GET /me/sign-ins": [200, { items: [], next_cursor: null }],
    "PUT /me/password": () =>
      confirmed
        ? [200, { stage: "full", required_steps: [] }]
        : [403, refused("reauthentication_required")],
    "POST /me/reauthenticate": () => {
      confirmed = true;
      return [204];
    },
  });
  open("/account");
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText("New password"), "a long new password{Enter}");
  const dialog = await screen.findByRole("dialog", { name: "Confirm it is you" });
  expect(dialog).toBeTruthy();
  await user.type(screen.getByLabelText("Password"), "current one{Enter}");
  expect(await screen.findByText("Password saved")).toBeTruthy();
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(calls.filter((c) => c === "PUT /me/password")).toHaveLength(2);
});
