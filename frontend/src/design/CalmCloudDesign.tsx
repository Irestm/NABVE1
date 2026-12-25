import type { DesignComponentProps } from "./types";
import "./CalmCloudDesign.css";

export function CalmCloudDesign({ state }: DesignComponentProps): JSX.Element {
  return (
    <div className={`calm-cloud-design calm-cloud-design--${state}`} aria-hidden="true">
      <div className="calm-cloud-design__halo" />
      <div className="calm-cloud-design__body">
        <span className="calm-cloud-design__puff calm-cloud-design__puff--base" />
        <span className="calm-cloud-design__puff calm-cloud-design__puff--1" />
        <span className="calm-cloud-design__puff calm-cloud-design__puff--2" />
        <span className="calm-cloud-design__puff calm-cloud-design__puff--3" />
        <span className="calm-cloud-design__puff calm-cloud-design__puff--4" />
      </div>
      <span className="calm-cloud-design__spark calm-cloud-design__spark--1" />
      <span className="calm-cloud-design__spark calm-cloud-design__spark--2" />
      <span className="calm-cloud-design__spark calm-cloud-design__spark--3" />
    </div>
  );
}
