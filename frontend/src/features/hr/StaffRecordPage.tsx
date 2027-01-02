import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import { type StaffRecord, api, send } from "../../api/client";
import { usePermissions } from "../../app/permissions";
import { Button, LinkButton, Page } from "../../components";
import { Loaded } from "../academics/data";
import { useStudentSchools } from "../students/data";
import { useHrData } from "./data";
import { Documents } from "./Documents";
import { Facts } from "./Facts";
import { Leaving } from "./Leaving";
import { RecordLeave } from "./RecordLeave";
import { StaffForm } from "./StaffForm";

/** One person's record. */
export function StaffRecordPage() {
  const { id = "" } = useParams();
  const record = useHrData(["one", id], () => send(api.GET("/hr/staff/{staff_id}", { params: { path: { staff_id: id } } })));
  return <Loaded query={record}>{(row) => <One record={row} />}</Loaded>;
}

function One({ record }: { record: StaffRecord }) {
  const { t } = useTranslation();
  const { can } = usePermissions();
  const found = useStudentSchools("hr.manage");
  const [editing, setEditing] = useState(false);
  const school = found.query.data?.find((s) => s.id === record.school_id);
  const campuses = (school?.campuses ?? []).filter((c) => c.status === "active" && can("hr.manage", record.school_id, c.id));
  return (
    <Page title={record.full_name} actions={<LinkButton to={`/staff-records?school=${record.school_id}`}>{t("staffing.staff.back")}</LinkButton>}>
      <Facts record={record} />
      {can("hr.manage", record.school_id, record.campus_id) && (
        <div>
          <Button onPress={() => setEditing(true)}>{t("staffing.staff.change")}</Button>
        </div>
      )}
      {can("hr.leave", record.school_id, record.campus_id) && <RecordLeave staffId={record.id} />}
      {can("hr.document", record.school_id, record.campus_id) && <Documents staffId={record.id} />}
      {can("hr.manage", record.school_id, record.campus_id) && <Leaving record={record} />}
      {editing && (
        <StaffForm
          schoolId={record.school_id}
          campuses={campuses}
          record={record}
          onClose={() => setEditing(false)}
          onSaved={() => setEditing(false)}
        />
      )}
    </Page>
  );
}
