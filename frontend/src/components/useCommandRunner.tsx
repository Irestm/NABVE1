import { Fragment, useCallback, useRef, useState } from "react";
import type { CSSProperties } from "react";
import { confirmCommand, runCommand } from "../api/client";
import type { CommandButtonDescriptor, CommandParamField } from "../types";
import { useQuickPanel } from "../quickPanel/context";
import { ConfirmDialog } from "./ConfirmDialog";
import "./CommandPanel.css";
import { serverText, t } from "../i18n";

const START_GAME_COMMAND = "start_board_game";
const CURRENT_GAME = "game:current";
const SET_VOLUME_COMMAND = "set_volume";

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

async function currentVolume(): Promise<string | null> {
  try {
    const percent = (await runCommand("get_volume")).result?.percent;
    return typeof percent === "number" ? String(Math.min(100, Math.max(0, Math.round(percent)))) : null;
  } catch (error) {
    console.error("Failed to read the current volume:", error);
    return null;
  }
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

interface CommandRunner {
  busyCommand: string | null;
  resultMessage: string;
  resultError: string;
  start: (command: CommandButtonDescriptor) => void;
  clear: () => void;
  dialog: JSX.Element | null;
}

export function useCommandRunner(): CommandRunner {
  const openFeature = useQuickPanel()?.open;
  const [resultMessage, setResultMessage] = useState("");
  const [resultError, setResultError] = useState("");
  const [busyCommand, setBusyCommand] = useState<string | null>(null);
  const [openCommand, setOpenCommand] = useState<CommandButtonDescriptor | null>(null);
  const [formValues, setFormValues] = useState<FormValues>({});
  const running = useRef(new Set<string>());

  const clear = useCallback((): void => {
    setResultMessage("");
    setResultError("");
  }, []);

  async function execute(command: CommandButtonDescriptor, params: Record<string, unknown>): Promise<void> {
    if (running.current.has(command.name)) {
      return;
    }
    running.current.add(command.name);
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
        if (command.name === START_GAME_COMMAND) {
          openFeature?.(CURRENT_GAME);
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
      running.current.delete(command.name);
      setBusyCommand((current) => (current === command.name ? null : current));
      setOpenCommand((current) => (current?.name === command.name ? null : current));
    }
  }

  async function openVolume(command: CommandButtonDescriptor): Promise<void> {
    setBusyCommand(command.name);
    const percent = await currentVolume();
    setBusyCommand(null);
    setFormValues({ ...defaultFormValues(command.params_schema ?? []), ...(percent !== null && { percent }) });
    setOpenCommand(command);
  }

  function start(command: CommandButtonDescriptor): void {
    clear();
    if (command.name === SET_VOLUME_COMMAND) {
      void openVolume(command);
      return;
    }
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
  const dialog = openCommand && (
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
  );

  return { busyCommand, resultMessage, resultError, start, clear, dialog };
}
