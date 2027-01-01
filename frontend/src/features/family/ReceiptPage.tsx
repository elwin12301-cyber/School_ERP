import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import { api, type FamilyChild, send } from "../../api/client";
import { LinkButton } from "../../components";
import { Loaded } from "../academics/data";
import { Receipt, type ShownReceipt } from "../fees/ReceiptPage";
import { ChildPage, useFamilyData, WithChild } from "./data";
import { FileButton } from "./FileButton";

export function ReceiptPage() {
  return <WithChild>{(child) => <One child={child} />}</WithChild>;
}

function One({ child }: { child: FamilyChild }) {
  const { t } = useTranslation();
  const { receipt: id = "" } = useParams();
  const params = { path: { student_id: child.student_id, receipt_id: id } };
  const query = useFamilyData(["receipt", child.student_id, id], () => send(api.GET("/family/children/{student_id}/receipts/{receipt_id}", { params })));
  return (
    <Loaded query={query}>
      {(r) => (
        <ChildPage
          child={child}
          title={t("fees.receiptNumber", { number: r.number })}
          actions={
            <>
              <FileButton
                name={`receipt-${r.number.replace(/[^\w-]+/g, "-")}.pdf`}
                load={() => send(api.GET("/family/children/{student_id}/receipts/{receipt_id}/file", { params, parseAs: "blob" }))}
              />
              <LinkButton to={`/family/${child.student_id}/fees`}>{t("fees.back")}</LinkButton>
            </>
          }
        >
          <Receipt receipt={{ ...(r.content as ShownReceipt), cancelled: r.cancelled }} />
        </ChildPage>
      )}
    </Loaded>
  );
}
