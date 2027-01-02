import { QueryClientProvider } from "@tanstack/react-query";
import { type ReactNode, useEffect } from "react";
import { I18nProvider, RouterProvider as AriaRouter } from "react-aria-components";
import { useTranslation } from "react-i18next";
import { BrowserRouter, Route, Routes, useNavigate } from "react-router";

import { ApiError } from "../api/client";
import { Button, Loading, Notice } from "../components";
import { ClassesPage } from "../features/academics/ClassesPage";
import { ClassPage } from "../features/academics/ClassPage";
import { CopyYear } from "../features/academics/CopyYear";
import { SectionPage } from "../features/academics/SectionPage";
import { SetupPage } from "../features/academics/SetupPage";
import { SubjectsPage } from "../features/academics/SubjectsPage";
import { YearPage } from "../features/academics/YearPage";
import { AccountPage } from "../features/account/AccountPage";
import { LowAttendance } from "../features/attendance/LowAttendance";
import { MonthPage } from "../features/attendance/MonthPage";
import { RegisterPage } from "../features/attendance/RegisterPage";
import { SchoolDaysPage } from "../features/attendance/SchoolDays";
import { TodayPage } from "../features/attendance/TodayPage";
import { LeaveRequestsPage } from "../features/attendance/LeaveRequestsPage";
import { AuditPage } from "../features/audit/AuditPage";
import { CircularsPage } from "../features/communication/CircularsPage";
import { MessagesPage } from "../features/communication/MessagesPage";
import { MyNotices } from "../features/communication/MyNotices";
import { CommSetupPage } from "../features/communication/SetupPage";
import { NotFound } from "../features/errors/NotFound";
import { CataloguePage } from "../features/library/CataloguePage";
import { DeskPage } from "../features/library/DeskPage";
import { MyLibraryPage } from "../features/library/MyLibraryPage";
import { LibraryReportPage } from "../features/library/ReportPage";
import { LibrarySetupPage } from "../features/library/SetupPage";
import { StockPage } from "../features/library/StockPage";
import { FleetPage } from "../features/transport/FleetPage";
import { RoutesPage } from "../features/transport/RoutesPage";
import { TransportSetupPage } from "../features/transport/SetupPage";
import { TripsPage } from "../features/transport/TripsPage";
import { Suspended } from "../features/errors/Suspended";
import { AdmissionSetup } from "../features/admissions/AdmissionSetup";
import { ApplicantFees } from "../features/admissions/ApplicantFees";
import { ApplicationPage } from "../features/admissions/ApplicationPage";
import { Applications } from "../features/admissions/Applications";
import { ClassPlaces, Places } from "../features/admissions/Places";
import { Enquiries } from "../features/admissions/Enquiries";
import { Overview as AdmissionOverview } from "../features/admissions/Overview";
import { EnterApplication } from "../features/admissions/EnterApplication";
import { AttendancePage as StaffAttendancePage } from "../features/hr/AttendancePage";
import { LeavePage as StaffLeavePage } from "../features/hr/LeavePage";
import { MyRecord } from "../features/hr/MyRecord";
import { PayrollPage } from "../features/hr/PayrollPage";
import { PersonPay } from "../features/hr/PersonPay";
import { StaffList } from "../features/hr/StaffList";
import { StaffRecordPage } from "../features/hr/StaffRecordPage";
import { ApplicantPaymentPage } from "../features/apply/ApplicantPayment";
import { ApplyPage } from "../features/apply/ApplyPage";
import { AssessmentsPage } from "../features/exams/AssessmentsPage";
import { CorrectionsPage } from "../features/exams/CorrectionsPage";
import { ExamSetup } from "../features/exams/ExamSetup";
import { ExamsPage } from "../features/exams/ExamsPage";
import { MarkSheetPage } from "../features/exams/MarkSheetPage";
import { PlanPage } from "../features/exams/PlanPage";
import { PreviewPage } from "../features/exams/PreviewPage";
import { ProgressPage } from "../features/exams/ProgressPage";
import { CardPage, ReportCardsPage, StudentCards } from "../features/exams/ReportCardsPage";
import { ResultSheetPage } from "../features/exams/ResultSheetPage";
import { SectionExams } from "../features/exams/SectionExams";
import { TimetablePage } from "../features/exams/TimetablePage";
import { AccountPage as FeeAccountPage } from "../features/fees/AccountPage";
import { ChargePage } from "../features/fees/ChargePage";
import { FeeSetup } from "../features/fees/FeeSetup";
import { FeesPage } from "../features/fees/FeesPage";
import { MyDay } from "../features/fees/MyDay";
import { OverduePage } from "../features/fees/OverduePage";
import { ReceiptPage } from "../features/fees/ReceiptPage";
import { ReportPage } from "../features/fees/ReportPage";
import { RequestsPage } from "../features/fees/RequestsPage";
import { FamilyPages } from "../features/family/FamilyPages";
import { LetterPage } from "../features/family/LetterPage";
import { CustomerPage } from "../features/platform/CustomerPage";
import { CustomersPage } from "../features/platform/CustomersPage";
import { OnboardPage } from "../features/platform/OnboardPage";
import { OnlinePaymentsPage } from "../features/payments/OnlinePaymentsPage";
import { PaymentSetupPage } from "../features/payments/PaymentSetupPage";
import { SettlementPage, SettlementsPage } from "../features/payments/SettlementsPage";
import { NoticePage } from "../features/portal-access/NoticePage";
import { SectionAccessPage } from "../features/portal-access/SectionAccessPage";
import { StudentAccessPage } from "../features/portal-access/StudentAccessPage";
import { RoleEditor } from "../features/roles/RoleEditor";
import { RolesPage } from "../features/roles/RolesPage";
import { OrganizationPage } from "../features/schools/OrganizationPage";
import { SchoolsPage } from "../features/schools/SchoolsPage";
import { ImportPage } from "../features/students/ImportPage";
import { PromotionPage } from "../features/students/PromotionPage";
import { SectionStudents } from "../features/students/SectionStudents";
import { StudentForm } from "../features/students/StudentForm";
import { StudentPage } from "../features/students/StudentPage";
import { StudentSettings } from "../features/students/StudentSettings";
import { StudentsPage } from "../features/students/StudentsPage";
import { AcceptInvitation } from "../features/sign-in/AcceptInvitation";
import { EntryLayout } from "../features/sign-in/EntryLayout";
import { GoogleReturn } from "../features/sign-in/GoogleReturn";
import { SignIn } from "../features/sign-in/SignIn";
import { StepScreen } from "../features/sign-in/StepScreen";
import { VerifyEmail } from "../features/sign-in/VerifyEmail";
import { ForgotPassword } from "../features/sign-in/recovery/ForgotPassword";
import { ResetPassword } from "../features/sign-in/recovery/ResetPassword";
import { InvitePage } from "../features/users/InvitePage";
import { UserPage } from "../features/users/UserPage";
import { UsersPage } from "../features/users/UsersPage";
import { showLanguage } from "../i18n";
import { ActionServices, useErrorText } from "./actions";
import { Navigation } from "./Navigation";
import { Overview } from "./Overview";
import { canAnywhere } from "./permissions";
import { MeContext, queryClient, useMe, useOrganizationContext, useSession } from "./session";

export function App() {
  const { i18n } = useTranslation();
  return (
    <QueryClientProvider client={queryClient}>
      <I18nProvider locale={i18n.language}>
        <BrowserRouter>
          <Links>
            <ActionServices>
              <Screens />
            </ActionServices>
          </Links>
        </BrowserRouter>
      </I18nProvider>
    </QueryClientProvider>
  );
}

function Links({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  return <AriaRouter navigate={(to) => void navigate(to)}>{children}</AriaRouter>;
}

function Screens() {
  const context = useOrganizationContext();
  if (context.isPending) return <Loading />;
  if (context.error instanceof ApiError) {
    if (context.error.code === "organization_suspended") return <Suspended />;
    if (context.error.code === "unknown_address") return <NotFound whole />;
  }
  if (context.isError) return <LoadProblem error={context.error} retry={() => void context.refetch()} />;
  return (
    <Routes>
      <Route element={<EntryLayout />}>
        <Route path="letter" element={<LetterPage />} />
        <Route path="invitation" element={<AcceptInvitation />} />
        <Route path="reset-password" element={<ResetPassword />} />
        <Route path="verify-email" element={<VerifyEmail />} />
        <Route path="google" element={<GoogleReturn />} />
        <Route path="forgot-password" element={<ForgotPassword />} />
      </Route>
      {/* For families without an account: no session is read here. */}
      <Route path="admissions" element={<ApplyPage />} />
      <Route path="admissions/pay/:payment" element={<ApplicantPaymentPage />} />
      <Route path="*" element={<SignedIn />} />
    </Routes>
  );
}

function LoadProblem({ error, retry }: { error: unknown; retry: () => void }) {
  const { t } = useTranslation();
  const errorText = useErrorText();
  return (
    <main className="entry">
      <div className="sheet">
        <Notice kind="error">
          <p>{errorText(error)}</p>
          <Button onPress={retry}>{t("common.tryAgain")}</Button>
        </Notice>
      </div>
    </main>
  );
}

function SignedIn() {
  const session = useSession();
  const context = useOrganizationContext();
  const state = session.data;
  const language =
    (state?.kind === "signed_in" && state.me.language) || context.data?.default_language || "en";
  useEffect(() => void showLanguage(language), [language]);

  if (session.isPending) return <Loading />;
  if (!state) return <LoadProblem error={session.error} retry={() => void session.refetch()} />;
  if (state.kind !== "signed_in") {
    return (
      <Routes>
        <Route element={<EntryLayout />}>
          <Route
            path="*"
            element={state.kind === "step" ? <StepScreen key={state.step} step={state.step} /> : <SignIn />}
          />
        </Route>
      </Routes>
    );
  }
  if (state.me.kind === "guardian") {
    return (
      <MeContext value={state.me}>
        <Navigation>
          <FamilyPages />
        </Navigation>
      </MeContext>
    );
  }
  return (
    <MeContext value={state.me}>
      <Navigation>
        <Routes>
          <Route index element={<Overview />} />
          <Route path="account" element={<AccountPage />} />
          <Route path="staff" element={<Allowed code="user.view" page={<UsersPage />} />} />
          <Route path="staff/new" element={<Allowed code="user.invite" page={<InvitePage />} />} />
          <Route path="staff/:id" element={<Allowed code="user.view" page={<UserPage />} />} />
          <Route path="roles" element={<Allowed code="role.view" page={<RolesPage />} />} />
          <Route path="roles/:id" element={<Allowed code="role.view" page={<RoleEditor />} />} />
          <Route path="schools" element={<Allowed code="school.view" page={<SchoolsPage />} />} />
          <Route path="academics" element={<Allowed code="academic.view" page={<SetupPage />} />} />
          <Route
            path="academics/years/:id/copy"
            element={<Allowed code="academic.manage" page={<CopyYear />} />}
          />
          <Route path="academics/years/:id" element={<Allowed code="academic.view" page={<YearPage />} />} />
          <Route
            path="academics/years/:id/classes/:classId"
            element={<Allowed code="academic.view" page={<ClassPage />} />}
          />
          <Route
            path="academics/schools/:id/classes"
            element={<Allowed code="academic.view" page={<ClassesPage />} />}
          />
          <Route
            path="academics/schools/:id/subjects"
            element={<Allowed code="academic.view" page={<SubjectsPage />} />}
          />
          <Route path="academics/sections/:id" element={<Allowed code="academic.view" page={<SectionPage />} />} />
          <Route path="attendance" element={<Allowed code="attendance.view" page={<TodayPage />} />} />
          <Route path="attendance/low" element={<Allowed code="attendance.view_all" page={<LowAttendance />} />} />
          <Route path="attendance/requests" element={<Allowed code="attendance.mark" page={<LeaveRequestsPage />} />} />
          <Route path="attendance/school-days" element={<Allowed code="attendance.view" page={<SchoolDaysPage />} />} />
          <Route
            path="attendance/sections/:id/month/:month"
            element={<Allowed code="attendance.view" page={<MonthPage />} />}
          />
          <Route path="attendance/sections/:id/:on" element={<Allowed code="attendance.view" page={<RegisterPage />} />} />
          <Route path="library" element={<Allowed code={["library.lend", "library.approve"]} page={<DeskPage />} />} />
          <Route path="library/catalogue" element={<Allowed code="library.view" page={<CataloguePage />} />} />
          <Route path="library/stock" element={<Allowed code={["library.manage", "library.approve"]} page={<StockPage />} />} />
          <Route path="library/reports" element={<Allowed code="library.view" page={<LibraryReportPage />} />} />
          <Route path="library/setup" element={<Allowed code="library.manage" page={<LibrarySetupPage />} />} />
          <Route path="my-library" element={<MyLibraryPage />} />
          <Route path="transport" element={<Allowed code="transport.view" page={<FleetPage />} />} />
          <Route path="transport/routes" element={<Allowed code="transport.view" page={<RoutesPage />} />} />
          <Route path="transport/trips" element={<Allowed code={["transport.view", "trip.mark"]} page={<TripsPage />} />} />
          <Route path="transport/setup" element={<Allowed code={["transport.manage", "transport.fees"]} page={<TransportSetupPage />} />} />
          <Route path="applications" element={<Allowed code="admission.view" page={<Applications />} />} />
          <Route path="applicant-fees" element={<Allowed code="admission.fee" page={<ApplicantFees />} />} />
          <Route path="applications/setup" element={<Allowed code="admission.view" page={<AdmissionSetup />} />} />
          <Route path="applications/new" element={<Allowed code="admission.handle" page={<EnterApplication />} />} />
          <Route path="applications/overview" element={<Allowed code="admission.view" page={<AdmissionOverview />} />} />
          <Route path="applications/enquiries" element={<Allowed code="admission.view" page={<Enquiries />} />} />
          <Route path="applications/places" element={<Allowed code="admission.view" page={<Places />} />} />
          <Route path="applications/classes/:id" element={<Allowed code="admission.view" page={<ClassPlaces />} />} />
          <Route path="applications/:id" element={<Allowed code="admission.view" page={<ApplicationPage />} />} />
          <Route path="staff-records" element={<Allowed code="hr.view" page={<StaffList />} />} />
          <Route path="staff-records/leave" element={<Allowed code="hr.view" page={<StaffLeavePage />} />} />
          <Route path="staff-records/attendance" element={<Allowed code="hr.attendance" page={<StaffAttendancePage />} />} />
          <Route path="staff-records/:id" element={<Allowed code="hr.view" page={<StaffRecordPage />} />} />
          <Route path="notices" element={<MyNotices />} />
          <Route path="circulars" element={<Allowed code={["circular.send", "circular.section"]} page={<CircularsPage />} />} />
          <Route path="circulars/setup" element={<Allowed code="message.setup" page={<CommSetupPage />} />} />
          <Route path="messages" element={<Allowed code={["message.converse", "message.oversee"]} page={<MessagesPage />} />} />
          <Route path="payroll" element={<PayrollPage />} />
          <Route path="payroll/staff/:id" element={<Allowed code="payroll.prepare" page={<PersonPay />} />} />
          <Route path="my-record" element={<MyRecord />} />
          <Route path="exams" element={<Allowed code="exam.view" page={<ExamsPage />} />} />
          <Route path="exams/setup" element={<Allowed code="exam.view" page={<ExamSetup />} />} />
          <Route path="exams/plans/:id/:classId" element={<Allowed code="exam.view" page={<PlanPage />} />} />
          <Route path="exams/timetable" element={<Allowed code="exam.view" page={<TimetablePage />} />} />
          <Route path="exams/progress" element={<Allowed code="result.view_all" page={<ProgressPage />} />} />
          <Route path="exams/corrections" element={<Allowed code="result.view" page={<CorrectionsPage />} />} />
          <Route path="exams/students/:id" element={<Allowed code="result.view" page={<StudentCards />} />} />
          <Route path="exams/cards/:id" element={<Allowed code="result.view" page={<CardPage />} />} />
          <Route path="exams/sections/:id" element={<Allowed code="result.view" page={<SectionExams />} />} />
          <Route path="exams/sections/:id/:kind/:period/remarks" element={<Allowed code="result.view" page={<AssessmentsPage />} />} />
          <Route path="exams/sections/:id/:kind/:period/preview" element={<Allowed code="result.publish" page={<PreviewPage />} />} />
          <Route path="exams/sections/:id/:kind/:period/cards" element={<Allowed code="result.view" page={<ReportCardsPage />} />} />
          <Route path="exams/sections/:id/:kind/:period/results" element={<Allowed code="result.view" page={<ResultSheetPage />} />} />
          <Route path="exams/:exam/sections/:section/subjects/:subject" element={<Allowed code="exam.view" page={<MarkSheetPage />} />} />
          <Route path="fees" element={<Allowed code="fee.view" page={<FeesPage />} />} />
          <Route path="fees/students/:id" element={<Allowed code="fee.view" page={<FeeAccountPage />} />} />
          <Route path="fees/receipts/:ids" element={<Allowed code="fee.view" page={<ReceiptPage />} />} />
          <Route path="fees/setup" element={<Allowed code="fee.view" page={<FeeSetup />} />} />
          <Route path="fees/charge" element={<Allowed code="fee.charge" page={<ChargePage />} />} />
          <Route path="fees/requests" element={<Allowed code="fee.view" page={<RequestsPage />} />} />
          <Route path="fees/overdue" element={<Allowed code="fee.view" page={<OverduePage />} />} />
          <Route path="fees/my-day" element={<Allowed code="fee.collect" page={<MyDay />} />} />
          <Route path="fees/reports" element={<Allowed code="fee.view" page={<ReportPage />} />} />
          <Route path="fees/online" element={<Allowed code="payment.view" page={<OnlinePaymentsPage />} />} />
          <Route path="fees/online/setup" element={<Allowed code="payment.view" page={<PaymentSetupPage />} />} />
          <Route path="fees/online/settlements" element={<Allowed code="payment.view" page={<SettlementsPage />} />} />
          <Route path="fees/online/settlements/:id" element={<Allowed code="payment.view" page={<SettlementPage />} />} />
          <Route path="students" element={<Allowed code="student.view" page={<StudentsPage />} />} />
          <Route path="students/new" element={<Allowed code="student.manage" page={<StudentForm />} />} />
          <Route path="students/import" element={<Allowed code="student.import" page={<ImportPage />} />} />
          <Route path="students/settings" element={<Allowed code="student.settings" page={<StudentSettings />} />} />
          <Route path="students/portal-notice" element={<Allowed code="portal.view" page={<NoticePage />} />} />
          <Route path="students/sections/:id/portal" element={<Allowed code="portal.view" page={<SectionAccessPage />} />} />
          <Route path="students/:id/portal" element={<Allowed code="portal.view" page={<StudentAccessPage />} />} />
          <Route path="students/sections/:id" element={<Allowed code="student.view" page={<SectionStudents />} />} />
          <Route
            path="students/sections/:id/promotion"
            element={<Allowed code="student.enrol" page={<PromotionPage />} />}
          />
          <Route path="students/:id" element={<Allowed code="student.view" page={<StudentPage />} />} />
          <Route
            path="organization"
            element={<Allowed code="organization.view" page={<OrganizationPage />} />}
          />
          <Route path="activity" element={<Allowed code="audit.view" page={<AuditPage />} />} />
          <Route
            path="customers"
            element={<Allowed code="platform.organizations" page={<CustomersPage />} />}
          />
          <Route
            path="customers/new"
            element={<Allowed code="platform.organizations" page={<OnboardPage />} />}
          />
          <Route
            path="customers/:id"
            element={<Allowed code="platform.organizations" page={<CustomerPage />} />}
          />
          <Route
            path="platform-activity"
            element={<Allowed code="platform.audit" page={<AuditPage platform />} />}
          />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </Navigation>
    </MeContext>
  );
}

/** A page someone may not use looks the same as one that does not exist. */
function Allowed({ code, page }: { code: string | string[]; page: ReactNode }) {
  const me = useMe();
  return [code].flat().some((c) => canAnywhere(me, c)) ? page : <NotFound />;
}
