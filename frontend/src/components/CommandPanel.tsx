import { useEffect, useRef, useState } from "react";
import type { CSSProperties, ReactNode } from "react";
import { Watch } from "lucide-react";
import { listCommandButtons } from "../api/client";
import { usePageActive } from "../hooks/usePageActive";
import type { CommandButtonDescriptor } from "../types";
import { DiscussionEndButton } from "./DiscussionEndButton";
import { GestureModeControl } from "./GestureModeControl";
import { useCommandRunner } from "./useCommandRunner";
import { COMMAND_ICONS } from "./commandIcons";
import { TOOLS, toPin } from "../quickPanel/catalog";
import { reveal, usePinTarget } from "../quickPanel/context";
import { Pinnable } from "../quickPanel/PinButton";
import "./CommandPanel.css";
import { phrase, serverText, show, t } from "../i18n";
import type { Phrase } from "../i18n";

const GROUP_LABELS: Record<string, Phrase> = {
  power: phrase("Питание и система"),
  sound: phrase("Звук"),
  windows: phrase("Окна и вкладки"),
  files: phrase("Файлы"),
  time_lang: phrase("Время и язык"),
  modes: phrase("Режимы"),
};
const GROUP_ORDER = ["power", "sound", "windows", "files", "time_lang", "modes"];
const GROUP_ACCENT: Record<string, string> = {
  power: "var(--accent-red)",
  sound: "var(--accent-blue)",
  windows: "var(--glow-listening)",
  files: "var(--accent-amber)",
  time_lang: "var(--accent-purple)",
  modes: "var(--accent-green)",
};
const DEFAULT_GROUP_ACCENT = "var(--accent-blue)";

function groupButtons(buttons: CommandButtonDescriptor[]): Array<[string, CommandButtonDescriptor[]]> {
  const byGroup = new Map<string, CommandButtonDescriptor[]>();
  for (const button of buttons) {
    const list = byGroup.get(button.group) ?? [];
    list.push(button);
    byGroup.set(button.group, list);
  }
  const ordered: Array<[string, CommandButtonDescriptor[]]> = [];
  for (const group of GROUP_ORDER) {
    const list = byGroup.get(group);
    if (list && list.length > 0) {
      ordered.push([group, list]);
      byGroup.delete(group);
    }
  }
  for (const [group, list] of byGroup) {
    ordered.push([group, list]);
  }
  return ordered;
}

function formatStopwatch(totalMs: number): string {
  const clamped = Math.max(0, totalMs);
  const centis = Math.floor(clamped / 10) % 100;
  const totalSeconds = Math.floor(clamped / 1000);
  const seconds = totalSeconds % 60;
  const minutes = Math.floor(totalSeconds / 60) % 60;
  const hours = Math.floor(totalSeconds / 3600);
  const cc = String(centis).padStart(2, "0");
  const ss = String(seconds).padStart(2, "0");
  const mm = String(minutes).padStart(2, "0");
  return hours > 0 ? `${hours}:${mm}:${ss}.${cc}` : `${mm}:${ss}.${cc}`;
}

function StopwatchControl({ accent }: { accent: string }): JSX.Element {
  const [expanded, setExpanded] = useState(false);
  const [running, setRunning] = useState(false);
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [accumulatedMs, setAccumulatedMs] = useState(0);
  const [nowMs, setNowMs] = useState(0);
  const boxRef = useRef<HTMLDivElement>(null);
  const pageActive = usePageActive();

  usePinTarget(TOOLS.stopwatch.id, () => {
    setExpanded(true);
    reveal(() => boxRef.current);
  });

  useEffect(() => {
    if (!running || startedAt == null || !pageActive) {
      return;
    }
    setNowMs(Date.now());
    const id = window.setInterval(() => setNowMs(Date.now()), 71);
    return () => window.clearInterval(id);
  }, [running, startedAt, pageActive]);

  useEffect(() => {
    if (!expanded) {
      return;
    }
    function onPointerDown(event: PointerEvent): void {
      if (boxRef.current && !boxRef.current.contains(event.target as Node)) {
        setExpanded(false);
      }
    }
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [expanded]);

  const shownMs = running && startedAt != null ? accumulatedMs + (nowMs - startedAt) : accumulatedMs;

  function start(): void {
    const t = Date.now();
    setStartedAt(t);
    setNowMs(t);
    setRunning(true);
  }

  function stop(): void {
    setAccumulatedMs((prev) => (startedAt != null ? prev + (Date.now() - startedAt) : prev));
    setStartedAt(null);
    setRunning(false);
  }

  function reset(): void {
    setAccumulatedMs(0);
    setStartedAt(null);
    setNowMs(0);
    setRunning(false);
  }

  if (!expanded) {
    return (
      <button
        type="button"
        className="command-panel__button"
        style={{ "--item-accent": accent } as CSSProperties}
        onClick={() => setExpanded(true)}
        title={t("Секундомер")}
      >
        <Watch size={22} />
        <span>{t("Секундомер")}</span>
      </button>
    );
  }

  return (
    <div
      ref={boxRef}
      className="command-panel__stopwatch"
      style={{ "--item-accent": accent } as CSSProperties}
    >
      <span className="command-panel__stopwatch-label">
        <Watch size={16} />{t(" Секундомер")}
      </span>
      <span className="command-panel__stopwatch-display">{formatStopwatch(shownMs)}</span>
      <span className="command-panel__stopwatch-actions">
        {running ? (
          <button type="button" onClick={stop}>
            {t("Стоп")}
          </button>
        ) : (
          <button type="button" onClick={start}>
            {t("Старт")}
          </button>
        )}
        <button type="button" onClick={reset} disabled={running || shownMs === 0}>
          {t("Сброс")}
        </button>
      </span>
    </div>
  );
}

function GestureTool({ children }: { children: ReactNode }): JSX.Element {
  const ref = useRef<HTMLDivElement>(null);
  usePinTarget(TOOLS.gestures.id, () => reveal(() => ref.current));
  return (
    <div ref={ref} className="command-panel__tool">
      <Pinnable pin={toPin(TOOLS.gestures)} title={t("Режим жестов")}>
        {children}
      </Pinnable>
    </div>
  );
}

export function CommandPanel(): JSX.Element {
  const [buttons, setButtons] = useState<CommandButtonDescriptor[]>([]);
  const [loadError, setLoadError] = useState("");
  const { busyCommand, resultMessage, resultError, start, dialog } = useCommandRunner();

  useEffect(() => {
    let cancelled = false;
    listCommandButtons()
      .then((list) => {
        if (!cancelled) {
          setButtons(list);
        }
      })
      .catch((error) => {
        console.error("Failed to load command buttons:", error);
        if (!cancelled) {
          setLoadError(t("Не удалось загрузить список команд."));
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const groups = groupButtons(buttons);

  return (
    <div className="section command-panel">
      <h3>{t("Команды")}</h3>
      {loadError && <p className="status-error">{loadError}</p>}

      {(resultMessage || resultError) && (
        <p
          className={
            resultError
              ? "status-error command-panel__result command-panel__result--top"
              : "command-panel__result command-panel__result--top"
          }
          role="status"
        >
          {resultError || resultMessage}
        </p>
      )}

      {groups.map(([group, groupCommands]) => (
        <div key={group} className="command-panel__group">
          <span
            className="command-panel__group-label"
            style={{ "--item-accent": GROUP_ACCENT[group] ?? DEFAULT_GROUP_ACCENT } as CSSProperties}
          >
            {show(GROUP_LABELS[group] ?? group)}
          </span>
          <div className="command-panel__grid">
            {group === "modes" && (
              <>
                <GestureTool>
                  <GestureModeControl accent={GROUP_ACCENT[group] ?? DEFAULT_GROUP_ACCENT} />
                </GestureTool>
                <DiscussionEndButton accent={GROUP_ACCENT[group] ?? DEFAULT_GROUP_ACCENT} />
              </>
            )}
            {group === "time_lang" && (
              <Pinnable pin={toPin(TOOLS.stopwatch)} title={t("Секундомер")}>
                <StopwatchControl accent={GROUP_ACCENT[group] ?? DEFAULT_GROUP_ACCENT} />
              </Pinnable>
            )}
            {groupCommands.map((command) => {
              if (command.name === "toggle_stopwatch") {
                return null;
              }
              const Icon = COMMAND_ICONS[command.icon];
              const label = serverText(command.label);
              return (
                <Pinnable
                  key={command.name}
                  pin={{ id: `command:${command.name}`, title: command.label, icon: command.icon }}
                  title={label}
                >
                  <button
                    type="button"
                    className="command-panel__button"
                    style={{ "--item-accent": GROUP_ACCENT[group] ?? DEFAULT_GROUP_ACCENT } as CSSProperties}
                    disabled={busyCommand === command.name}
                    onClick={() => start(command)}
                    title={serverText(command.description)}
                  >
                    {Icon && <Icon size={22} />}
                    <span>{label}</span>
                  </button>
                </Pinnable>
              );
            })}
          </div>
        </div>
      ))}

      {dialog}
    </div>
  );
}
