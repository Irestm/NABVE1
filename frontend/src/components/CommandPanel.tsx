import { Fragment, useEffect, useRef, useState } from "react";
import type { CSSProperties, ReactNode } from "react";
import {
  AlarmClockOff,
  Battery,
  BatteryCharging,
  CircleStop,
  DownloadCloud,
  FolderInput,
  FolderPlus,
  Gamepad2,
  Languages,
  Lock,
  MessagesSquare,
  Minimize2,
  Moon,
  PackagePlus,
  Power,
  RefreshCw,
  Timer,
  Trash2,
  Volume2,
  VolumeX,
  Watch,
  X,
} from "lucide-react";
import { confirmCommand, listCommandButtons, runCommand } from "../api/client";
import { usePageActive } from "../hooks/usePageActive";
import type { CommandButtonDescriptor, CommandParamField } from "../types";
import { ConfirmDialog } from "./ConfirmDialog";
import { DiscussionEndButton } from "./DiscussionEndButton";
import { GestureModeControl } from "./GestureModeControl";
import "./CommandPanel.css";
import { phrase, serverText, show, t } from "../i18n";
import type { Phrase } from "../i18n";

const ICONS: Record<string, (props: { size?: number }) => ReactNode> = {
  Power,
  RefreshCw,
  Volume2,
  VolumeX,
  Minimize2,
  X,
  FolderPlus,
  FolderInput,
  Trash2,
  Languages,
  Battery,
  BatteryCharging,
  DownloadCloud,
  Gamepad2,
  Lock,
  MessagesSquare,
  Moon,
  PackagePlus,
  Timer,
  AlarmClockOff,
  Watch,
  CircleStop,
};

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

type FormValues = Record<string, string>;

function defaultFormValues(schema: CommandParamField[]): FormValues {
  const values: FormValues = {};
  for (const field of schema) {
    if (field.type === "select" && field.options && field.options.length > 0) {
      values[field.name] = field.options[0];
    } else if (field.type === "number") {
      values[field.name] = String(field.min ?? 0);
    } else {
      values[field.name] = "";
    }
  }
  return values;
}

function isFormComplete(schema: CommandParamField[], values: FormValues): boolean {
  return schema.every((field) => field.optional || (values[field.name] ?? "").trim() !== "");
}

function toParams(schema: CommandParamField[], values: FormValues): Record<string, unknown> {
  const params: Record<string, unknown> = {};
  for (const field of schema) {
    const raw = values[field.name] ?? "";
    if (field.optional && raw.trim() === "") {
      continue;
    }
    params[field.name] = field.type === "number" ? Number(raw) : raw;
  }
  return params;
}

function timerParamsFromHMS(values: FormValues): Record<string, unknown> {
  const hours = Math.max(0, Math.floor(Number(values.h) || 0));
  const minutes = Math.max(0, Math.floor(Number(values.m) || 0));
  const seconds = Math.max(0, Math.floor(Number(values.s) || 0));
  const totalSeconds = hours * 3600 + minutes * 60 + seconds;
  if (totalSeconds <= 0) {
    return {};
  }
  return { minutes: totalSeconds / 60 };
}

const TIMER_PRESETS_MIN = [1, 3, 5, 10, 15] as const;

function TimerFields({
  values,
  onChange,
}: {
  values: FormValues;
  onChange: (name: string, value: string) => void;
}): JSX.Element {
  const parts = [
    { name: "h", label: t("ч"), max: 23 },
    { name: "m", label: t("мин"), max: 59 },
    { name: "s", label: t("сек"), max: 59 },
  ] as const;
  return (
    <div className="command-panel__timer">
      <div className="command-panel__timer-fields">
        {parts.map((part, index) => (
          <Fragment key={part.name}>
            {index > 0 && <span className="command-panel__timer-colon">:</span>}
            <label className="command-panel__timer-part">
              <span className="command-panel__timer-unit">{part.label}</span>
              <input
                type="number"
                inputMode="numeric"
                min={0}
                max={part.max}
                value={values[part.name] ?? "0"}
                onChange={(event) => onChange(part.name, event.target.value)}
              />
            </label>
          </Fragment>
        ))}
      </div>
      <div className="command-panel__timer-presets">
        {TIMER_PRESETS_MIN.map((minutes) => (
          <button
            key={minutes}
            type="button"
            onClick={() => {
              onChange("h", "0");
              onChange("m", String(minutes));
              onChange("s", "0");
            }}
          >
            {minutes}{t(" мин")}
          </button>
        ))}
      </div>
    </div>
  );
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

function ParamFields({
  schema,
  values,
  onChange,
}: {
  schema: CommandParamField[];
  values: FormValues;
  onChange: (name: string, value: string) => void;
}): JSX.Element {
  return (
    <div className="command-panel__form-fields">
      {schema.map((field) => (
        <label key={field.name} className="command-panel__form-field">
          <span>{serverText(field.label)}</span>
          {field.type === "select" && field.options ? (
            <select value={values[field.name] ?? ""} onChange={(event) => onChange(field.name, event.target.value)}>
              {field.options.map((option) => (
                <option key={option} value={option}>
                  {serverText(option)}
                </option>
              ))}
            </select>
          ) : field.type === "number" && field.min != null && field.max != null ? (
            <span className="command-panel__slider-row">
              <input
                type="range"
                min={field.min}
                max={field.max}
                value={values[field.name] ?? field.min}
                onChange={(event) => onChange(field.name, event.target.value)}
                style={
                  {
                    "--range-fill": `${
                      (((Number(values[field.name] ?? field.min) - field.min) / (field.max - field.min)) * 100).toFixed(2)
                    }%`,
                  } as CSSProperties
                }
              />
              <span className="command-panel__slider-value">{values[field.name]}</span>
            </span>
          ) : (
            <input
              type={field.type === "number" ? "number" : "text"}
              value={values[field.name] ?? ""}
              onChange={(event) => onChange(field.name, event.target.value)}
            />
          )}
        </label>
      ))}
    </div>
  );
}

const NAVIGATE_TO_GAMES_ON: ReadonlySet<string> = new Set(["start_board_game"]);

interface CommandPanelProps {
  onNavigateToGames?: () => void;
}

export function CommandPanel({ onNavigateToGames }: CommandPanelProps): JSX.Element {
  const [buttons, setButtons] = useState<CommandButtonDescriptor[]>([]);
  const [loadError, setLoadError] = useState("");
  const [resultMessage, setResultMessage] = useState("");
  const [resultError, setResultError] = useState("");
  const [busyCommand, setBusyCommand] = useState<string | null>(null);
  const [openCommand, setOpenCommand] = useState<CommandButtonDescriptor | null>(null);
  const [formValues, setFormValues] = useState<FormValues>({});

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

  async function execute(command: CommandButtonDescriptor, params: Record<string, unknown>): Promise<void> {
    setBusyCommand(command.name);
    setResultError("");
    try {
      let response = await runCommand(command.name, params);
      if (response.status === "confirmation_required" && response.token) {
        response = await confirmCommand(response.token, true);
      }
      if (response.status === "failed") {
        setResultError(response.message || t("Не удалось выполнить «{label}».", { label: serverText(command.label) }));
      } else {
        setResultMessage(response.message || t("Команда «{label}» выполнена.", { label: serverText(command.label) }));
        if (NAVIGATE_TO_GAMES_ON.has(command.name) && onNavigateToGames) {
          onNavigateToGames();
          setTimeout(() => {
            document
              .querySelector(".board-games-panel__board")
              ?.scrollIntoView({ behavior: "smooth", block: "center" });
          }, 360);
        }
      }
    } catch (error) {
      console.error(`Command ${command.name} failed:`, error);
      setResultError(t("Не удалось выполнить «{label}».", { label: serverText(command.label) }));
    } finally {
      setBusyCommand(null);
      setOpenCommand(null);
    }
  }

  function handleClick(command: CommandButtonDescriptor): void {
    setResultMessage("");
    setResultError("");
    if ((command.params_schema && command.params_schema.length > 0) || command.dangerous) {
      if (command.name === "toggle_timer") {
        setFormValues({ h: "0", m: "5", s: "0" });
      } else {
        setFormValues(command.params_schema ? defaultFormValues(command.params_schema) : {});
      }
      setOpenCommand(command);
      return;
    }
    void execute(command, {});
  }

  const schema = openCommand?.params_schema ?? null;
  const formReady = !schema || isFormComplete(schema, formValues);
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
                <GestureModeControl accent={GROUP_ACCENT[group] ?? DEFAULT_GROUP_ACCENT} />
                <DiscussionEndButton accent={GROUP_ACCENT[group] ?? DEFAULT_GROUP_ACCENT} />
              </>
            )}
            {group === "time_lang" && (
              <StopwatchControl accent={GROUP_ACCENT[group] ?? DEFAULT_GROUP_ACCENT} />
            )}
            {groupCommands.map((command) => {
              if (command.name === "toggle_stopwatch") {
                return null;
              }
              const Icon = ICONS[command.icon];
              return (
                <button
                  key={command.name}
                  type="button"
                  className="command-panel__button"
                  style={{ "--item-accent": GROUP_ACCENT[group] ?? DEFAULT_GROUP_ACCENT } as CSSProperties}
                  disabled={busyCommand === command.name}
                  onClick={() => handleClick(command)}
                  title={serverText(command.description)}
                >
                  {Icon && <Icon size={22} />}
                  <span>{serverText(command.label)}</span>
                </button>
              );
            })}
          </div>
        </div>
      ))}

      {openCommand && (
        <ConfirmDialog
          title={openCommand.dangerous ? t("Вы уверены? — {label}", { label: serverText(openCommand.label) }) : serverText(openCommand.label)}
          message={
            openCommand.dangerous
              ? t("Это действие необратимо. Подтвердите, что хотите его выполнить.")
              : openCommand.name === "toggle_timer"
                ? t("Введите время. Пусто (0:00:00) — отменить все активные таймеры.")
                : t("Заполните параметры и подтвердите выполнение.")
          }
          tone={openCommand.dangerous ? "danger" : "neutral"}
          confirmLabel={openCommand.dangerous ? t("Да, выполнить") : t("Выполнить")}
          busy={busyCommand === openCommand.name}
          confirmDisabled={!formReady}
          onCancel={() => setOpenCommand(null)}
          onConfirm={() => {
            if (!formReady) {
              return;
            }
            const params =
              openCommand.name === "toggle_timer"
                ? timerParamsFromHMS(formValues)
                : schema
                  ? toParams(schema, formValues)
                  : {};
            void execute(openCommand, params);
          }}
        >
          {openCommand.name === "toggle_timer" ? (
            <TimerFields
              values={formValues}
              onChange={(name, value) => setFormValues((prev) => ({ ...prev, [name]: value }))}
            />
          ) : (
            schema && (
              <ParamFields
                schema={schema}
                values={formValues}
                onChange={(name, value) => setFormValues((prev) => ({ ...prev, [name]: value }))}
              />
            )
          )}
        </ConfirmDialog>
      )}
    </div>
  );
}
