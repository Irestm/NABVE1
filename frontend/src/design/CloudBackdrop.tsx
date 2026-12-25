import type { CSSProperties } from "react";
import type { DesignComponentProps } from "./types";
import "./CloudBackdrop.css";

type CloudSide = "left" | "right";

interface DriftingCloud {
  top: number;
  side: CloudSide;
  scale: number;
  blur: number;
  opacity: number;
  duration: number;
  delay: number;
}

const CLOUDS: DriftingCloud[] = [
  { top: 2, side: "left", scale: 0.3, blur: 2, opacity: 0.45, duration: 130, delay: -30 },
  { top: 8.5, side: "right", scale: 0.36, blur: 1.6, opacity: 0.5, duration: 100, delay: -60 },
  { top: 15, side: "left", scale: 0.4, blur: 1.4, opacity: 0.55, duration: 96, delay: -70 },
  { top: 21.5, side: "right", scale: 0.46, blur: 1, opacity: 0.65, duration: 85, delay: -20 },
  { top: 28, side: "left", scale: 0.5, blur: 0.6, opacity: 0.72, duration: 80, delay: -16 },
  { top: 34.5, side: "right", scale: 0.3, blur: 2.2, opacity: 0.42, duration: 140, delay: -95 },
  { top: 41, side: "left", scale: 0.28, blur: 2.4, opacity: 0.4, duration: 150, delay: -110 },
  { top: 47.5, side: "right", scale: 0.44, blur: 1, opacity: 0.62, duration: 90, delay: -46 },
  { top: 54, side: "left", scale: 0.36, blur: 1.6, opacity: 0.52, duration: 105, delay: -75 },
  { top: 60.5, side: "right", scale: 0.52, blur: 0.3, opacity: 0.8, duration: 70, delay: -40 },
  { top: 67, side: "left", scale: 0.34, blur: 1.8, opacity: 0.48, duration: 120, delay: -6 },
  { top: 73.5, side: "right", scale: 0.4, blur: 1.4, opacity: 0.56, duration: 98, delay: -52 },
  { top: 80, side: "left", scale: 0.46, blur: 0.8, opacity: 0.68, duration: 86, delay: -56 },
  { top: 86.5, side: "right", scale: 0.36, blur: 1.6, opacity: 0.52, duration: 110, delay: -80 },
  { top: 93, side: "left", scale: 0.5, blur: 0.5, opacity: 0.75, duration: 76, delay: -26 },
];

const PUFFS: readonly string[] = ["base", "1", "2", "3", "4"];

export function CloudBackdrop(_props: DesignComponentProps): JSX.Element {
  return (
    <div className="cloud-backdrop">
      {CLOUDS.map((cloud, index) => (
        <div
          key={index}
          className={`cloud-backdrop__cloud cloud-backdrop__cloud--${cloud.side}`}
          style={
            {
              top: `${cloud.top}%`,
              "--cloud-scale": cloud.scale,
              "--cloud-opacity": cloud.opacity,
              filter: `blur(${cloud.blur}px)`,
              animationDuration: `${cloud.duration}s`,
              animationDelay: `${cloud.delay}s`,
            } as CSSProperties
          }
        >
          {PUFFS.map((puff) => (
            <span key={puff} className={`cloud-backdrop__puff cloud-backdrop__puff--${puff}`} />
          ))}
        </div>
      ))}
    </div>
  );
}
