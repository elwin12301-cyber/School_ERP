import createClient from "openapi-fetch";

import type { components as AdmissionComponents, paths as AdmissionPaths } from "./admissions";
import type { components as AcademicComponents, paths as AcademicPaths } from "./academics";
import type { components as AttendanceComponents, paths as AttendancePaths } from "./attendance";
import type { components as CommComponents, paths as CommPaths } from "./communication";
import type { components as ExamComponents, paths as ExamPaths } from "./exams";
import type { components as FeeComponents, paths as FeePaths } from "./fees";
import type { components as PortalComponents, paths as PortalPaths } from "./portal";
import type { components as HrComponents, paths as HrPaths } from "./hr";
import type { components as LibraryComponents, paths as LibraryPaths } from "./library";
import type { components, paths } from "./schema";
import type { components as TransportComponents, paths as TransportPaths } from "./transport";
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
type Comm = CommComponents["schemas"];
export type Circular = Comm["Circular"];
export type CircularAudience = Comm["Audience"];
export type Reached = Comm["Reached"];
export type News = Comm["News"];
export type Conversation = Comm["Conversation"];
export type MessageThread = Comm["Thread"];
export type Overseen = Comm["Overseen"];
export type MessagingSettings = Comm["MessagingSettings"];
export type PhoneAccount = Comm["Way"];
export type NoticeRule = Comm["Rule"];
export type Preference = Comm["Preference"];
type Transport = TransportComponents["schemas"];
export type TransportSettings = Transport["TransportSettings"];
export type Vehicle = Transport["Vehicle"];
export type Crew = Transport["Crew"];
export type TransportPaper = Transport["Paper"];
export type TransportRoute = Transport["Route"];
export type Allocation = Transport["Allocation"];
export type Trip = Transport["Trip"];
export type TripSummary = Transport["TripSummary"];
export type SafetyEvent = Transport["SafetyEvent"];
export type Maintenance = Transport["Maintenance"];
export type VehiclePosition = Transport["Position"];
export type FamilyTransport = Transport["FamilyTransport"];
export type TransportCharged = Transport["ChargeResult"];
export type StopAmounts = Transport["Amounts"];
type Library = LibraryComponents["schemas"];
export type LibrarySettings = Library["LibrarySettings"];
export type LibraryTitle = Library["LibraryTitle"];
export type LibraryTitleDetail = Library["LibraryTitleDetail"];
export type LibraryCopy = Library["LibraryCopy"];
export type LibraryBorrower = Library["LibraryBorrower"];
export type LibraryLoan = Library["LibraryLoan"];
export type LibraryCharge = Library["LibraryCharge"];
export type LibraryReservation = Library["LibraryReservation"];
export type LibraryCard = Library["LibraryCard"];
export type LibraryReturned = Library["LibraryReturned"];
export type LibraryStockCheck = Library["LibraryStockCheck"];
export type LibraryScanned = Library["LibraryScanned"];
export type LibraryReport = Library["LibraryReport"];
export type LibraryDigital = Library["LibraryDigital"];
export type LibraryMine = Library["LibraryMine"];
export type LibraryImportResult = Library["LibraryImportResult"];
export type FamilyLibrary = Library["FamilyLibrary"];
type Hr = HrComponents["schemas"];
export type StaffRecord = Hr["Staff"];
export type StaffLeave = Hr["Leave"];
export type StaffDayList = Hr["DayList"];
export type StaffMonth = Hr["Month"];
export type SalarySlip = Hr["Slip"];
export type PayMonth = Hr["PayMonth"];
export type SalaryPart = Hr["Part"];
export type StaffNumbers = Hr["Private"];
export type LeaveType = Hr["LeaveType"];
export type LeaveBalance = Hr["Balance"];
export type StaffSettings = Hr["Settings"];
export type StaffDocument = Hr["Document"];
export type StaffCorrection = Hr["Correction"];
type Admissions = AdmissionComponents["schemas"];
export type AdmissionSettings = Admissions["Settings"];
export type AdmissionRound = Admissions["Round"];
export type RoundClass = Admissions["RoundClass"];
export type PublicSchool = Admissions["PublicSchool"];
export type MyApplication = Admissions["MyApplication"];
export type ApplicantPayment = Admissions["Attempt"];
export type AdmissionStep = Admissions["Step"];
export type StepResult = Admissions["Result"];
export type Enquiry = Admissions["EnquiryOut"];
export type Applicant = Admissions["Application"];
export type ApplicationLine = Admissions["ApplicationLine"];
export type AdmissionCheck = Admissions["Check"];
export type Seats = Admissions["Seats"];
export type FeeLine = Admissions["FeeLine"];
export type ApplicantReceipt = Admissions["Receipt"];
export type ApplicationSend = Admissions["ApplicationSend"];
export type AdmissionDocument = RoundClass["documents"] extends (infer K)[] | undefined ? K : never;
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
type Exams = ExamComponents["schemas"];
export type ExamSettings = Exams["ExamSettings"];
export type GradingScale = Exams["GradingScale"];
export type ExamArea = Exams["Area"];
export type Exam = Exams["Exam"];
export type ExamPlan = Exams["Plan"];
export type PlanCopyResult = Exams["PlanCopyResult"];
export type ExamTimetable = Exams["Timetable"];
export type SheetSummary = Exams["SheetSummary"];
export type MarkSheet = Exams["MarkSheet"];
export type MarkState = Exams["Mark"]["state"];
export type SaveProblem = Exams["SaveProblem"];
export type Assessments = Exams["Assessments"];
export type ResultPreview = Exams["Preview"];
export type ResultContent = Exams["ResultContent"];
export type Publication = Exams["Publication"];
export type ReportCard = Exams["ReportCard"];
export type ResultSheet = Exams["ResultSheet"];
export type ResultCorrection = Exams["Correction"];
export type PeriodKind = Publication["kind"];
type Portal = PortalComponents["schemas"];
export type PortalNotice = Portal["PortalNotice"];
export type PortalAccess = Portal["PortalAccess"];
export type SectionAccessResult = Portal["SectionAccessResult"];
export type PortalLetter = Portal["Letter"];
export type LetterFound = Portal["LetterFound"];
export type Family = Portal["Family"];
export type FamilyChild = Portal["Child"];
export type ChildOverview = Portal["ChildOverview"];
export type FamilyAttendance = Portal["FamilyAttendance"];
export type FamilyResult = Portal["FamilyResult"];
export type FamilyCard = Portal["FamilyCard"];
export type FamilyPaper = Portal["FamilyPaper"];
export type FamilyLeave = Portal["FamilyLeave"];
export type FamilyFees = Portal["FamilyFees"];
export type FamilyReceipt = Portal["FamilyReceipt"];
export type FamilyPayment = Portal["Payment"];
export type LeaveRequest = Portal["LeaveRequest"];
export type ResultRelease = Portal["Release"];
export type PaymentSetup = Portal["PaymentSetup"];
export type OnlinePayment = Portal["OnlinePayment"];
export type Settlement = Portal["Settlement"];
export type SettlementDetail = Portal["SettlementDetail"];
export type PaymentProblem = Portal["Problem"];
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

export const api = createClient<paths & AcademicPaths & StudentPaths & AttendancePaths & FeePaths & ExamPaths & PortalPaths & AdmissionPaths & HrPaths & CommPaths & TransportPaths & LibraryPaths>({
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
