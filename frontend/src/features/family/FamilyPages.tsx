import { useTranslation } from "react-i18next";
import { Link, Navigate, Route, Routes } from "react-router";

import { api, type Family, type PortalNotice, send } from "../../api/client";
import { useAction } from "../../app/actions";
import { Button, EmptyState, Form, Page } from "../../components";
import { Loaded } from "../academics/data";
import { AccountPage } from "../account/AccountPage";
import { FamilyMessagesPage, FamilyNewsPage } from "../communication/FamilyNews";
import { NotFound } from "../errors/NotFound";
import { useSectionName } from "../students/data";
import { AttendancePage } from "./AttendancePage";
import { ChildOverviewPage } from "./ChildOverviewPage";
import { FAMILY, useFamily } from "./data";
import { ExamPapersPage } from "./ExamPapersPage";
import { FeesPage } from "./FeesPage";
import { LeavePage } from "./LeavePage";
import { PaymentPage } from "./PaymentPage";
import { PayPage } from "./PayPage";
import { ReceiptPage } from "./ReceiptPage";
import { FamilyLibraryPage } from "./LibraryPage";
import { TransportPage } from "./TransportPage";
import { CardPage, ResultsPage } from "./ResultsPages";

/** Everything a guardian can open. */
export function FamilyPages() {
  return (
    <Routes>
      <Route path="account" element={<AccountPage />} />
      <Route path="*" element={<AfterNotice />} />
    </Routes>
  );
}

/** The privacy notice of each school comes before anything about the child (FR-034). */
function AfterNotice() {
  return (
    <Loaded query={useFamily()}>
      {(family) => {
        const notice = family.notices[0];
        if (notice) return <ReadNotice key={notice.school_id} notice={notice} family={family} />;
        return (
          <Routes>
            <Route index element={<Home family={family} />} />
            <Route path="family/:child" element={<ChildOverviewPage />} />
            <Route path="family/:child/attendance" element={<AttendancePage />} />
            <Route path="family/:child/results" element={<ResultsPage />} />
            <Route path="family/:child/results/:card" element={<CardPage />} />
            <Route path="family/:child/exams" element={<ExamPapersPage />} />
            <Route path="family/:child/fees" element={<FeesPage />} />
            <Route path="family/:child/receipts/:receipt" element={<ReceiptPage />} />
            <Route path="family/pay/:child" element={<PayPage />} />
            <Route path="family/pay/:child/:payment" element={<PaymentPage />} />
            <Route path="family/:child/leave" element={<LeavePage />} />
            <Route path="family/:child/messages" element={<FamilyMessagesPage />} />
            <Route path="family/:child/transport" element={<TransportPage />} />
            <Route path="family/:child/library" element={<FamilyLibraryPage />} />
            <Route path="news" element={<FamilyNewsPage />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        );
      }}
    </Loaded>
  );
}

function ReadNotice({ notice, family }: { notice: PortalNotice; family: Family }) {
  const { t } = useTranslation();
  const read = useAction(
    () =>
      send(
        api.POST("/family/notice-readings", {
          body: { school_id: notice.school_id, number: notice.number },
        }),
      ),
    { refresh: [FAMILY] },
  );
  // A child's school is named in the list of children. A family may have several schools.
  const several = new Set(family.children.map((c) => c.school_name)).size > 1;
  return (
    <Page title={t("family.notice.title")}>
      {several && <p>{t("family.notice.several")}</p>}
      <p className="prose">{notice.text}</p>
      <Form error={read.error} onSubmit={() => void read.run()}>
        <p className="hint">{t("family.notice.hint")}</p>
        <div className="actions">
          <Button type="submit" kind="primary" isPending={read.pending}>
            {t("family.notice.action")}
          </Button>
        </div>
      </Form>
    </Page>
  );
}

function Home({ family }: { family: Family }) {
  const { t } = useTranslation();
  const name = useSectionName();
  const only = family.children.length === 1 ? family.children[0] : undefined;
  if (only) return <Navigate to={`/family/${only.student_id}`} replace />;
  return (
    <Page title={t("overview.title", { name: family.full_name })}>
      {!family.children.length && <EmptyState>{t("family.noChildren")}</EmptyState>}
      <ul className="plain">
        {family.children.map((c) => (
          <li key={c.student_id}>
            <span>
              <Link to={`/family/${c.student_id}`}>{c.full_name}</Link>
              <span className="hint">
                {[c.class_name && name({ class_name: c.class_name, section_name: c.section_name }), c.school_name].filter(Boolean).join(", ")}
              </span>
            </span>
          </li>
        ))}
      </ul>
    </Page>
  );
}
