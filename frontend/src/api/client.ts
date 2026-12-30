import createClient from "openapi-fetch";

import type { components, paths } from "./schema";

type Schemas = components["schemas"];
export type Me = Schemas["Me"];
export type User = Schemas["User"];
export type Role = Schemas["Role"];
export type School = Schemas["School"];
export type Campus = Schemas["Campus"];
export type Assignment = Schemas["Assignment"];
export type AssignmentCreate = Schemas["AssignmentCreate"];
export type Organization = Schemas["Organization"];
export type PlatformOrganization = Schemas["PlatformOrganization"];
export type AuditEvent = Schemas["AuditEvent"];
export type SignInContext = Schemas["SignInContext"];
export type SignInResult = Schemas["SignInResult"];
export type Step = SignInResult["required_steps"][number];

/** A refused request. `message` is already translated by the server when there is one. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message = "",
    readonly fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

export const api = createClient<paths>({
  baseUrl: `${window.location.origin}/api/v1`,
  fetch: (request) => window.fetch(request),
});

type Answer<T> = Promise<{ data?: T; error?: unknown; response: Response }>;

/** Returns the data, or throws an ApiError. Every call to the API goes through here. */
export async function send<T>(request: Answer<T>): Promise<T> {
  let answer: Awaited<Answer<T>>;
  try {
    answer = await request;
  } catch {
    throw new ApiError(0, "offline");
  }
  if (answer.response.ok) return answer.data as T;
  const error = answer.error as Partial<Schemas["Error"]> | string | undefined;
  if (typeof error === "object" && error.code) {
    throw new ApiError(answer.response.status, error.code, error.message, error.fields);
  }
  throw new ApiError(answer.response.status, "server_error");
}
