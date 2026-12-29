import type { ReactNode } from "react";
import { Check, Plus } from "lucide-react";
import type { StoredPin } from "../api/quickPanel";
import { t } from "../i18n";
import { useQuickPanel } from "./context";
import "./PinButton.css";

interface PinButtonProps {
  pin: StoredPin;
  title: string;
}

export function PinButton({ pin, title }: PinButtonProps): JSX.Element | null {
  const panel = useQuickPanel();
  if (!panel?.pins) {
    return null;
  }
  const pinned = panel.pins.some((item) => item.id === pin.id);
  const label = pinned
    ? t("Убрать из быстрого доступа: {title}", { title })
    : t("Закрепить в быстром доступе: {title}", { title });
  return (
    <button
      type="button"
      className={`pin-button${pinned ? " pin-button--on" : ""}`}
      aria-pressed={pinned}
      aria-label={label}
      title={label}
      onClick={() => panel.toggle(pin)}
    >
      {pinned ? <Check size={14} /> : <Plus size={14} />}
    </button>
  );
}

export function Pinnable({ pin, title, children }: PinButtonProps & { children: ReactNode }): JSX.Element {
  return (
    <div className="pinnable">
      {children}
      <PinButton pin={pin} title={title} />
    </div>
  );
}
