import type { ReactNode } from "react";
import { Dialog as AriaDialog, Heading, Modal, ModalOverlay } from "react-aria-components";
import { useTranslation } from "react-i18next";

import type { ApiError } from "../api/client";
import { Button } from "./Button";
import { Form, TextField } from "./Form";

type Props = { title: string; children: ReactNode; onClose: () => void; closable?: boolean };

/** Keeps keyboard focus inside while open, and returns it when closed. */
export function Dialog({ title, children, onClose, closable = true }: Props) {
  return (
    <ModalOverlay
      className="overlay"
      isOpen
      onOpenChange={(open) => !open && onClose()}
      isDismissable={false}
      isKeyboardDismissDisabled={!closable}
    >
      <Modal className="modal">
        <AriaDialog className="dialog">
          <Heading slot="title">{title}</Heading>
          {children}
        </AriaDialog>
      </Modal>
    </ModalOverlay>
  );
}

type ConfirmProps = {
  title: string;
  children: ReactNode;
  action: string;
  danger?: boolean;
  askReason?: boolean;
  pending: boolean;
  error: ApiError | null;
  onConfirm: (reason: string) => void;
  onClose: () => void;
};

/** Explains a serious action before it happens, and records a reason where one is required. */
export function ConfirmDialog(props: ConfirmProps) {
  const { t } = useTranslation();
  return (
    <Dialog title={props.title} onClose={props.onClose}>
      <Form error={props.error} onSubmit={(values) => props.onConfirm(values.reason ?? "")}>
        <div>{props.children}</div>
        {props.askReason && (
          <TextField
            name="reason"
            label={t("common.reason")}
            hint={t("common.reasonHint")}
            isRequired
            minLength={3}
            maxLength={500}
            autoFocus
          />
        )}
        <div className="actions">
          <Button type="submit" kind={props.danger ? "danger" : "primary"} isPending={props.pending}>
            {props.action}
          </Button>
          <Button onPress={props.onClose}>{t("common.cancel")}</Button>
        </div>
      </Form>
    </Dialog>
  );
}
