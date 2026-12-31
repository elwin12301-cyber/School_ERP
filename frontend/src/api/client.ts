import createClient from "openapi-fetch";

import type { components as AcademicComponents, paths as AcademicPaths } from "./academics";
import type { components as AttendanceComponents, paths as AttendancePaths } from "./attendance";
import type { components as FeeComponents, paths as FeePaths } from "./fees";
import type { components, paths } from "./schema";
import type { components as StudentComponents, paths as StudentPaths } from "./students";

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
type Academic = AcademicComponents["schemas"];
export type AcademicYear = Academic["AcademicYear"];
export type YearProgress = Academic["YearProgress"];
export type YearCopyResult = Academic["YearCopyResult"];
export type Board = Academic["Board"];
export type SchoolClass = Academic["SchoolClass"];
export type Subject = Academic["Subject"];
export type YearClass = Academic["YearClass"];
export type Combination = Academic["Combination"];
export type ClassSubjectInput = Academic["ClassSubjectInput"];
export type ClassSubjectsResult = Academic["ClassSubjectsResult"];
export type SchoolSection = Academic["Section"];
export type SectionTeachers = Academic["SectionTeachers"];
export type TeacherAssignment = Academic["TeacherAssignment"];
export type OwnTeaching = Academic["OwnTeaching"];
type Records = StudentComponents["schemas"];
export type Student = Records["Student"];
export type StudentSummary = Records["StudentSummary"];
export type StudentSearch = Records["StudentSearch"];
export type Place = Records["Place"];
export type Admission = Records["Admission"];
export type GuardianLink = Records["GuardianLink"];
export type GuardianMatch = Records["GuardianMatch"];
export type SectionList = Records["SectionList"];
export type PromotionPlan = Records["PromotionPlan"];
export type PromotionResult = Records["PromotionResult"];
export type StudentImport = Records["Import"];
export type StudentDocument = Records["Document"];
export type StudentSettings = Records["StudentSettings"];
export type ConsentPurpose = Records["ConsentPurpose"];
export type House = Records["House"];
type Attendance = AttendanceComponents["schemas"];
export type Register = Attendance["Register"];
export type Mark = Attendance["Mark"];
export type MarkStatus = Attendance["MarkInput"]["status"];
export type DayKind = Attendance["Register"]["day"];
export type SectionDay = Attendance["SectionDay"];
export type Absence = Attendance["Absence"];
export type Leave = Attendance["Leave"];
export type SchoolDays = Attendance["SchoolDays"];
export type CalendarDay = Attendance["CalendarDay"];
export type AttendanceSettings = Attendance["AttendanceSettings"];
type Fees = FeeComponents["schemas"];
export type FeeAccount = Fees["Account"];
export type FeeDue = Fees["Due"];
export type FeeEntry = Fees["Entry"];
export type FeeHead = Fees["FeeHead"];
export type FeePlan = Fees["FeePlan"];
export type FeeReceipt = Fees["Receipt"];
export type FeeRequest = Fees["FeeRequest"];
export type FeeSettings = Fees["FeeSettings"];
export type ConcessionKind = Fees["ConcessionKind"];
export type FeeMethod = Fees["Collect"]["method"];
export type OverdueStudent = Fees["OverdueStudent"];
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

export const api = createClient<paths & AcademicPaths & StudentPaths & AttendancePaths & FeePaths>({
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
