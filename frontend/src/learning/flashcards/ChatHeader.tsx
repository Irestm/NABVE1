import type { ReactNode } from "react";
import { ArrowLeft } from "lucide-react";

interface ChatHeaderProps {
  title: string;
  subtitle: string;
  avatar: ReactNode;
  backLabel: string;
  backDisabled?: boolean;
  onBack: () => void;
  children?: ReactNode;
}

export function ChatHeader({
  title,
  subtitle,
  avatar,
  backLabel,
  backDisabled,
  onBack,
  children,
}: ChatHeaderProps): JSX.Element {
  return (
    <header className="ql-header">
      <button type="button" className="ql-icon-button" disabled={backDisabled} onClick={onBack} aria-label={backLabel}>
        <ArrowLeft size={22} />
      </button>
      {avatar}
      <div className="ql-header__text">
        <h2 className="ql-header__title">{title}</h2>
        {subtitle && <p className="ql-muted">{subtitle}</p>}
      </div>
      <div className="ql-header__actions">{children}</div>
    </header>
  );
}
