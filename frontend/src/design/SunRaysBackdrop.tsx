import type { DesignComponentProps } from "./types";
import "./SunRaysBackdrop.css";

export function SunRaysBackdrop(_props: DesignComponentProps): JSX.Element {
  return (
    <div className="sun-rays">
      <div className="sun-rays__beams" />
      <div className="sun-rays__disc" />
    </div>
  );
}
