import { useEffect, useRef } from "react";
import type { CSSProperties } from "react";
import type { DesignId } from "./types";
import "./BlobBackdrop.css";

const EXCLUDED_DESIGNS: ReadonlySet<DesignId> = new Set(["pixel", "clown"]);

interface BlobColorPair {
  a: string;
  b: string;
}

const BLOB_COLORS: Partial<Record<DesignId, BlobColorPair>> = {
  sun: { a: "#ffd60a", b: "#ff8c00" },
  cloud_calm: { a: "#3b6bff", b: "#9b30ff" },
  cloud_green: { a: "#ffd60a", b: "#6b8e23" },
};

const DEFAULT_COLORS: BlobColorPair = { a: "#2f6dff", b: "#ff3b3b" };

const MERGE_GLOW_COLOR = "#b400ff";
const MERGE_GLOW_START = 0.55;

const SPIRAL_DURATION_MS = 3400;
const SPIRAL_START = 0.35;
const SPIRAL_TURNS = 1.75;

function easeInOutQuint(t: number): number {
  return t < 0.5 ? 16 * Math.pow(t, 5) : 1 - Math.pow(-2 * t + 2, 5) / 2;
}

interface BlobBackdropProps {
  designId: DesignId;
  convergeTo?: { x: number; y: number } | null;
  onConverged?: () => void;
}

export function BlobBackdrop({ designId, convergeTo, onConverged }: BlobBackdropProps): JSX.Element | null {
  const blobARef = useRef<HTMLDivElement>(null);
  const blobBRef = useRef<HTMLDivElement>(null);
  const mergeGlowRef = useRef<HTMLDivElement>(null);
  const rafRef = useRef<number | null>(null);

  useEffect(() => {
    function cancelSpiral(): void {
      if (rafRef.current !== null) {
        cancelAnimationFrame(rafRef.current);
        rafRef.current = null;
      }
    }

    if (!convergeTo) {
      cancelSpiral();
      for (const ref of [blobARef, blobBRef]) {
        if (ref.current) {
          ref.current.style.cssText = "";
        }
      }
      if (mergeGlowRef.current) {
        mergeGlowRef.current.style.cssText = "";
      }
      return;
    }

    const target = convergeTo;
    const entries = [
      { ref: blobARef, direction: 1 },
      { ref: blobBRef, direction: -1 },
    ] as const;

    const starts = entries.map(({ ref }) => {
      const el = ref.current;
      if (!el) {
        return { x: target.x, y: target.y };
      }
      const rect = el.getBoundingClientRect();
      return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
    });

    for (const { ref } of entries) {
      const el = ref.current;
      if (!el) {
        continue;
      }
      el.style.position = "fixed";
      el.style.right = "auto";
      el.style.bottom = "auto";
      el.style.transform = "translate(-50%, -50%)";
      el.style.animation = "none";
      el.style.transition = "none";
    }

    if (mergeGlowRef.current) {
      const el = mergeGlowRef.current;
      el.style.position = "fixed";
      el.style.left = `${target.x}px`;
      el.style.top = `${target.y}px`;
      el.style.transform = "translate(-50%, -50%)";
      el.style.transition = "none";
      el.style.opacity = "0";
    }

    const startTime = performance.now();

    function tick(now: number): void {
      const t = Math.min(1, (now - startTime) / SPIRAL_DURATION_MS);
      const radiusT = easeInOutQuint(t);
      const spiralProgress = Math.max(0, Math.min(1, (t - SPIRAL_START) / (1 - SPIRAL_START)));
      const spiralEase = spiralProgress * spiralProgress;

      entries.forEach(({ ref, direction }, index) => {
        const el = ref.current;
        if (!el) {
          return;
        }
        const start = starts[index];
        const dx = target.x - start.x;
        const dy = target.y - start.y;
        const dist = Math.hypot(dx, dy);
        const baseAngle = Math.atan2(dy, dx) + Math.PI;
        const radius = dist * (1 - radiusT);
        const angle = baseAngle + direction * spiralEase * SPIRAL_TURNS * Math.PI * 2;
        el.style.left = `${target.x + Math.cos(angle) * radius}px`;
        el.style.top = `${target.y + Math.sin(angle) * radius}px`;
      });

      if (mergeGlowRef.current) {
        const glowProgress = Math.max(0, Math.min(1, (t - MERGE_GLOW_START) / (1 - MERGE_GLOW_START)));
        mergeGlowRef.current.style.opacity = String(glowProgress * glowProgress);
      }

      if (t < 1) {
        rafRef.current = requestAnimationFrame(tick);
      } else {
        rafRef.current = null;
        onConverged?.();
      }
    }

    tick(startTime);

    return () => {
      cancelSpiral();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [convergeTo]);

  if (EXCLUDED_DESIGNS.has(designId)) {
    return null;
  }

  const colors = BLOB_COLORS[designId] ?? DEFAULT_COLORS;
  const style = { "--blob-color-a": colors.a, "--blob-color-b": colors.b } as CSSProperties;

  return (
    <div className="blob-backdrop" style={style} aria-hidden="true">
      <div ref={blobARef} className="blob-backdrop__blob blob-backdrop__blob--a">
        <div className="blob-backdrop__blob-inner blob-backdrop__blob-inner--a" />
      </div>
      <div ref={blobBRef} className="blob-backdrop__blob blob-backdrop__blob--b">
        <div className="blob-backdrop__blob-inner blob-backdrop__blob-inner--b" />
      </div>
      {designId === "eye" && (
        <div
          ref={mergeGlowRef}
          className="blob-backdrop__merge-glow"
          style={{ "--merge-glow-color": MERGE_GLOW_COLOR } as CSSProperties}
        />
      )}
    </div>
  );
}
