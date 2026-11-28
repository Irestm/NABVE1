import { useEffect, useRef, useState } from "react";
import type { CSSProperties, ReactNode } from "react";
import { ErrorBoundary } from "./ErrorBoundary";
import "./CollapsibleCard.css";

export type CollapsibleCardAccent = "purple" | "blue" | "amber" | "green" | "red" | "cyan";

const ACCENT_VARS: Record<CollapsibleCardAccent, string> = {
  purple: "var(--accent-purple)",
  blue: "var(--accent-blue)",
  amber: "var(--accent-amber)",
  green: "var(--accent-green)",
  red: "var(--accent-red)",
  cyan: "var(--glow-listening)",
};

interface CollapsibleCardProps {
  title: string;
  icon: ReactNode;
  accent: CollapsibleCardAccent;
  defaultOpen?: boolean;
  openSignal?: number;
  children: ReactNode;
}

export function CollapsibleCard({
  title,
  icon,
  accent,
  defaultOpen = false,
  openSignal,
  children,
}: CollapsibleCardProps): JSX.Element {
  const [open, setOpen] = useState(defaultOpen);
  const style = { "--section-accent": ACCENT_VARS[accent] } as CSSProperties;
  const prevSignal = useRef(openSignal);

  useEffect(() => {
    if (openSignal !== undefined && openSignal !== prevSignal.current) {
      setOpen(true);
    }
    prevSignal.current = openSignal;
  }, [openSignal]);

  return (
    <div className="collapsible-card" style={style}>
      <button
        type="button"
        className={`collapsible-card__header${open ? " collapsible-card__header--open" : ""}`}
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
      >
        <span className="collapsible-card__icon" aria-hidden="true">
          {icon}
        </span>
        <span className="collapsible-card__title">{title}</span>
        <span className="collapsible-card__chevron" aria-hidden="true">
          ›
        </span>
      </button>
      <div className={`collapsible-card__body-wrapper${open ? " collapsible-card__body-wrapper--open" : ""}`}>
        <div className="collapsible-card__body">
          <ErrorBoundary label={title}>{children}</ErrorBoundary>
        </div>
      </div>
    </div>
  );
}
