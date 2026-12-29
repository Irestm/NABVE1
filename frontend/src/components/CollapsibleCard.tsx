import { useEffect, useRef, useState } from "react";
import type { CSSProperties, ReactNode } from "react";
import { ErrorBoundary } from "./ErrorBoundary";
import "./CollapsibleCard.css";

interface CollapsibleCardProps {
  title: string;
  icon: ReactNode;
  color: string;
  defaultOpen?: boolean;
  openSignal?: number;
  action?: ReactNode;
  children: ReactNode;
}

export function CollapsibleCard({
  title,
  icon,
  color,
  defaultOpen = false,
  openSignal,
  action,
  children,
}: CollapsibleCardProps): JSX.Element {
  const [open, setOpen] = useState(defaultOpen);
  const style = { "--section-accent": color } as CSSProperties;
  const prevSignal = useRef(openSignal);

  useEffect(() => {
    if (openSignal !== undefined && openSignal !== prevSignal.current) {
      setOpen(true);
    }
    prevSignal.current = openSignal;
  }, [openSignal]);

  return (
    <div className="collapsible-card" style={style}>
      <div className="collapsible-card__top">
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
        {action}
      </div>
      <div className={`collapsible-card__body-wrapper${open ? " collapsible-card__body-wrapper--open" : ""}`}>
        <div className="collapsible-card__body">
          <ErrorBoundary label={title}>{children}</ErrorBoundary>
        </div>
      </div>
    </div>
  );
}
