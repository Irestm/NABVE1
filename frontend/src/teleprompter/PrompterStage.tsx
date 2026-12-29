import type { CSSProperties, ReactNode, Ref } from "react";
import { useMemo } from "react";
import type { PrompterSettings } from "../api/teleprompter";
import { fontPixels } from "./engine";
import { sanitizeHtml } from "./richText";
import "./PrompterStage.css";

const FONTS: Record<PrompterSettings["font_family"], string> = {
  sans: "var(--font-body)",
  serif: 'Georgia, "Times New Roman", serif',
  mono: "ui-monospace, Consolas, monospace",
};

export interface StageSize {
  width: number;
  height: number;
}

interface PrompterStageProps {
  html: string;
  settings: PrompterSettings;
  size: StageSize;
  countdown: number;
  trackRef?: Ref<HTMLDivElement>;
  offset?: number;
  children?: ReactNode;
}

function backgroundOf(settings: PrompterSettings): string {
  return `color-mix(in srgb, ${settings.background_color} ${settings.background_opacity}%, transparent)`;
}

export function PrompterStage({
  html,
  settings,
  size,
  countdown,
  trackRef,
  offset,
  children,
}: PrompterStageProps): JSX.Element {
  const content = useMemo(() => ({ __html: sanitizeHtml(html) }), [html]);
  const font = fontPixels(settings, size.width);
  const line = font * settings.line_height;
  const center = (size.height * settings.reading_line) / 100;
  const pointers = settings.pointers;
  const stageStyle = {
    width: size.width,
    height: size.height,
    background: backgroundOf(settings),
    color: settings.text_color,
    transform: `scale(${settings.mirror_horizontal ? -1 : 1}, ${settings.mirror_vertical ? -1 : 1})`,
    "--tp-center": `${center}px`,
    "--tp-line": `${line}px`,
    "--tp-font": `${font}px`,
    "--tp-pointer": settings.pointer_color,
  } as CSSProperties;
  const trackStyle: CSSProperties = {
    top: center - line / 2,
    left: `${(100 - settings.text_width) / 2}%`,
    width: `${settings.text_width}%`,
    fontFamily: FONTS[settings.font_family],
    fontSize: font,
    lineHeight: settings.line_height,
    letterSpacing: `${settings.letter_spacing}em`,
    wordSpacing: `${settings.word_spacing}em`,
    ...(offset === undefined ? {} : { transform: `translate3d(0, ${-offset}px, 0)` }),
  };

  return (
    <div className="tp-stage" style={stageStyle}>
      {pointers === "bar" && <div className="tp-stage__bar" />}
      <div className={`tp-stage__window${settings.focus_fade ? " tp-stage__window--fade" : ""}`}>
        <div className="tp-stage__track" ref={trackRef} style={trackStyle} dangerouslySetInnerHTML={content} />
      </div>
      {(pointers === "left" || pointers === "both") && <div className="tp-stage__pointer tp-stage__pointer--left" />}
      {(pointers === "right" || pointers === "both") && <div className="tp-stage__pointer tp-stage__pointer--right" />}
      {countdown > 0 && (
        <div className="tp-stage__countdown" role="timer">
          <span key={countdown}>{countdown}</span>
        </div>
      )}
      {children}
    </div>
  );
}
