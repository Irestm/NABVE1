import type { DesignComponentProps } from "./types";
import "./SunDesign.css";

export function SunDesign({ state }: DesignComponentProps): JSX.Element {
  return (
    <div className={`sun-design sun-design--${state}`} aria-hidden="true">
      <div className="sun-design__corona" />
      <div className="sun-design__flares" />
      <div className="sun-design__flares sun-design__flares--reverse" />
      <div className="sun-design__surface">
        <div className="sun-design__granules" />
        <div className="sun-design__glint" />
      </div>
    </div>
  );
}
