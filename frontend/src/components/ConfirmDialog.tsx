import type { ReactNode } from "react";
import { createPortal } from "react-dom";
import "./ConfirmDialog.css";
import { t } from "../i18n";

interface ConfirmDialogProps {
  title: string;
  message: string;
  confirmLabel?: string;
  busy?: boolean;
  confirmDisabled?: boolean;
  tone?: "danger" | "neutral";
  onConfirm: () => void;
  onCancel: () => void;
  children?: ReactNode;
}

export function ConfirmDialog({
  title,
  message,
  confirmLabel = t("Подтвердить"),
  busy = false,
  confirmDisabled = false,
  tone = "danger",
  onConfirm,
  onCancel,
  children,
}: ConfirmDialogProps): JSX.Element {
  return createPortal(
    <div className="confirm-overlay">
      <div className="confirm-overlay__backdrop" onClick={onCancel} />
      <div
        className={`confirm-panel${tone === "neutral" ? " confirm-panel--neutral" : ""}`}
        role="alertdialog"
        aria-modal="true"
        aria-label={title}
      >
        <h3 className="confirm-panel__title">{title}</h3>
        <p className="confirm-panel__message">{message}</p>
        {children}
        <div className="confirm-panel__actions">
          <button type="button" className="confirm-panel__cancel" onClick={onCancel} disabled={busy}>
            {t("Отмена")}
          </button>
          <button
            type="button"
            className="confirm-panel__confirm"
            onClick={onConfirm}
            disabled={busy || confirmDisabled}
          >
            {busy ? "..." : confirmLabel}
          </button>
        </div>
      </div>
    </div>,
    document.body,
  );
}
