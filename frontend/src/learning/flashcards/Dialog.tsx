import { useEffect } from "react";
import type { ReactNode } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";
import { t } from "../../i18n";

interface DialogProps {
  title: string;
  onClose: () => void;
  children: ReactNode;
}

export function Dialog({ title, onClose, children }: DialogProps): JSX.Element {
  useEffect(() => {
    function onKey(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        onClose();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return createPortal(
    <div className="ql-portal ql">
      <div className="ql-dialog-backdrop" role="presentation">
        <div className="ql-dialog" role="dialog" aria-modal="true" aria-label={title}>
          <div className="ql-dialog__head">
            <h2 className="ql-dialog__title">{title}</h2>
            <button type="button" className="ql-icon-button" onClick={onClose} aria-label={t("Закрыть")}>
              <X size={20} />
            </button>
          </div>
          {children}
        </div>
      </div>
    </div>,
    document.body,
  );
}
