import type { CSSProperties } from "react";

const PALETTE_SIZE = 7;

interface AvatarProps {
  seed: number;
  title: string;
  percent?: number;
  symbol?: string;
}

function initial(title: string): string {
  const letter = title.match(/[\p{L}\p{N}]/u);
  return letter ? letter[0].toUpperCase() : "#";
}

export function Avatar({ seed, title, percent = 0, symbol }: AvatarProps): JSX.Element {
  const style = { "--ql-done": `${percent}%` } as CSSProperties;
  return (
    <span className={`ql-avatar${percent > 0 ? " ql-avatar--ring" : ""}`} style={style} aria-hidden="true">
      <span className={`ql-avatar__face ql-avatar__face--${seed % PALETTE_SIZE}`}>{symbol ?? initial(title)}</span>
    </span>
  );
}
