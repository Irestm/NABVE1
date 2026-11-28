import type { CSSProperties, ReactNode } from "react";
import "./IntegrationTile.css";

interface IntegrationTileProps {
  name: string;
  icon: ReactNode;
  brandColor: string;
  active: boolean;
  onClick: () => void;
}

export function IntegrationTile({ name, icon, brandColor, active, onClick }: IntegrationTileProps): JSX.Element {
  const style = { "--brand-color": brandColor } as CSSProperties;
  return (
    <button
      type="button"
      className={`integration-tile${active ? " integration-tile--active" : ""}`}
      style={style}
      onClick={onClick}
      aria-expanded={active}
    >
      <span className="integration-tile__icon">{icon}</span>
      <span className="integration-tile__name">{name}</span>
    </button>
  );
}
