import { useEffect, useState } from "react";
import type { CSSProperties, ReactNode } from "react";
import type { PrompterKey, PrompterSettings } from "../api/teleprompter";
import { phrase, t } from "../i18n";
import type { Phrase } from "../i18n";
import type { PrompterCopy, PrompterDisplay } from "./desktop";
import { MAX_VELOCITY } from "./engine";
import { comboLabel, comboOf } from "./keys";
import type { SettingsPatch } from "./usePrompterSettings";

export interface ScreenChoice {
  displayId: number | null;
  copies: PrompterCopy[];
}

interface SettingsPaneProps {
  settings: PrompterSettings;
  onChange: (patch: SettingsPatch) => void;
  displays: PrompterDisplay[];
  screens: ScreenChoice;
  onScreens: (choice: ScreenChoice) => void;
  desktop: boolean;
}

interface Option<T extends string> {
  id: T;
  label: Phrase;
}

const FONTS: Option<PrompterSettings["font_family"]>[] = [
  { id: "sans", label: phrase("Обычный") },
  { id: "serif", label: phrase("С засечками") },
  { id: "mono", label: phrase("Моно") },
];
const POINTERS: Option<PrompterSettings["pointers"]>[] = [
  { id: "both", label: phrase("Стрелки с двух сторон") },
  { id: "left", label: phrase("Стрелка слева") },
  { id: "right", label: phrase("Стрелка справа") },
  { id: "bar", label: phrase("Полоса") },
  { id: "none", label: phrase("Без указателя") },
];
const LINE_PRESETS = [
  { value: 15, label: phrase("Сверху") },
  { value: 50, label: phrase("Посередине") },
  { value: 80, label: phrase("Снизу") },
];
const END_OPTIONS: Option<PrompterSettings["at_end"]>[] = [
  { id: "stop", label: phrase("Остановиться") },
  { id: "loop", label: phrase("Начать сначала") },
];
const KEY_LABELS: Record<PrompterKey, Phrase> = {
  toggle: phrase("Пуск и пауза"),
  faster: phrase("Быстрее"),
  slower: phrase("Медленнее"),
  reverse: phrase("Обратный ход"),
  fast_forward: phrase("Перемотка вперёд, держать"),
  rewind: phrase("Перемотка назад, держать"),
  page_forward: phrase("Экран вперёд"),
  page_back: phrase("Экран назад"),
  next_marker: phrase("Следующая метка"),
  previous_marker: phrase("Предыдущая метка"),
  restart: phrase("В начало"),
  fullscreen: phrase("Во весь экран"),
};

function Section({ title, open, children }: { title: string; open?: boolean; children: ReactNode }): JSX.Element {
  return (
    <details className="tp-section" open={open}>
      <summary>{title}</summary>
      <div className="tp-section__body">{children}</div>
    </details>
  );
}

interface SliderProps {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  unit?: string;
  onChange: (value: number) => void;
}

function Slider({ label, value, min, max, step = 1, unit = "", onChange }: SliderProps): JSX.Element {
  return (
    <label className="tp-slider">
      <span>{label}</span>
      <output>
        {value}
        {unit}
      </output>
      <input
        type="range"
        aria-label={label}
        min={min}
        max={max}
        step={step}
        value={value}
        style={{ "--range-fill": `${((value - min) / (max - min)) * 100}%` } as CSSProperties}
        onChange={(event) => onChange(Number(event.target.value))}
      />
    </label>
  );
}

function Toggle({
  label,
  checked,
  onChange,
}: {
  label: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
}): JSX.Element {
  return (
    <label className="tp-toggle">
      <input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} />
      <span>{label}</span>
    </label>
  );
}

function ColorInput({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (color: string) => void;
}): JSX.Element {
  return (
    <label className="tp-color">
      <span>{label}</span>
      <input type="color" value={value} onChange={(event) => onChange(event.target.value)} />
    </label>
  );
}

function Choice<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: Option<T>[];
  onChange: (value: T) => void;
}): JSX.Element {
  return (
    <label className="tp-choice">
      <span>{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value as T)}>
        {options.map((option) => (
          <option key={option.id} value={option.id}>
            {t(option.label)}
          </option>
        ))}
      </select>
    </label>
  );
}

function KeyBindings({ settings, onChange }: Pick<SettingsPaneProps, "settings" | "onChange">): JSX.Element {
  const [editing, setEditing] = useState<PrompterKey | null>(null);

  useEffect(() => {
    if (!editing) {
      return undefined;
    }
    const target = editing;
    function onKeyDown(event: KeyboardEvent): void {
      const combo = comboOf(event);
      if (!combo) {
        return;
      }
      event.preventDefault();
      event.stopPropagation();
      setEditing(null);
      if (combo === "Escape") {
        return;
      }
      const keys = { ...settings.keys };
      for (const name of Object.keys(keys) as PrompterKey[]) {
        if (keys[name] === combo) {
          keys[name] = "";
        }
      }
      keys[target] = combo;
      onChange({ keys });
    }
    window.addEventListener("keydown", onKeyDown, true);
    return () => window.removeEventListener("keydown", onKeyDown, true);
  }, [editing, onChange, settings.keys]);

  return (
    <>
      {(Object.keys(KEY_LABELS) as PrompterKey[]).map((name) => (
        <div key={name} className="tp-binding">
          <span>{t(KEY_LABELS[name])}</span>
          <button
            type="button"
            className="button--secondary"
            aria-label={t("Изменить клавишу: {action}", { action: t(KEY_LABELS[name]) })}
            onClick={() => setEditing(name)}
          >
            {editing === name ? t("Нажмите…") : comboLabel(settings.keys[name]) || "—"}
          </button>
        </div>
      ))}
      <p className="tp-note">{t("Цифры 1–9 и 0 сразу ставят скорость, Esc закрывает суфлёр.")}</p>
    </>
  );
}

function ScreenSection({
  settings,
  onChange,
  displays,
  screens,
  onScreens,
}: Omit<SettingsPaneProps, "desktop">): JSX.Element {
  const main = displays.find((display) => display.id === screens.displayId) ?? displays.find((item) => item.primary);
  const others = displays.filter((display) => display.id !== main?.id);

  function displayName(display: PrompterDisplay, index: number): string {
    const name = display.label || t("Экран {number}", { number: index + 1 });
    return `${name} · ${display.width}×${display.height}`;
  }

  function setCopy(displayId: number, copy: PrompterCopy | null): void {
    const rest = screens.copies.filter((item) => item.displayId !== displayId);
    onScreens({ ...screens, copies: copy ? [...rest, copy] : rest });
  }

  return (
    <>
      <label className="tp-choice">
        <span>{t("Показывать на")}</span>
        <select
          value={main?.id ?? ""}
          onChange={(event) => onScreens({ ...screens, displayId: Number(event.target.value) })}
        >
          {displays.map((display, index) => (
            <option key={display.id} value={display.id}>
              {displayName(display, index)}
            </option>
          ))}
        </select>
      </label>
      <Toggle
        label={t("Во весь экран")}
        checked={settings.fullscreen}
        onChange={(fullscreen) => onChange({ fullscreen })}
      />
      <Toggle
        label={t("Поверх других окон")}
        checked={settings.always_on_top}
        onChange={(always_on_top) => onChange({ always_on_top })}
      />
      {others.map((display) => {
        const copy = screens.copies.find((item) => item.displayId === display.id);
        return (
          <div key={display.id} className="tp-copy">
            <Toggle
              label={t("Копия: {screen}", { screen: displayName(display, displays.indexOf(display)) })}
              checked={copy !== undefined}
              onChange={(on) => setCopy(display.id, on ? { displayId: display.id, mirror: false } : null)}
            />
            {copy && (
              <Toggle
                label={t("Отразить копию")}
                checked={copy.mirror}
                onChange={(mirror) => setCopy(display.id, { ...copy, mirror })}
              />
            )}
          </div>
        );
      })}
    </>
  );
}

export function SettingsPane(props: SettingsPaneProps): JSX.Element {
  const { settings, onChange, desktop } = props;
  return (
    <div className="tp-settings">
      <Section title={t("Скорость")} open>
        <Slider
          label={t("Скорость")}
          value={settings.velocity}
          min={0}
          max={MAX_VELOCITY}
          onChange={(velocity) => onChange({ velocity })}
        />
        <Slider
          label={t("Множитель скорости")}
          value={settings.base_speed}
          min={0.1}
          max={5}
          step={0.1}
          unit="×"
          onChange={(base_speed) => onChange({ base_speed })}
        />
        <Slider
          label={t("Рост между ступенями")}
          value={settings.curve}
          min={0.5}
          max={2}
          step={0.05}
          onChange={(curve) => onChange({ curve })}
        />
      </Section>
      <Section title={t("Текст и цвета")} open>
        <Slider
          label={t("Размер шрифта")}
          value={settings.font_size}
          min={2}
          max={20}
          step={0.5}
          onChange={(font_size) => onChange({ font_size })}
        />
        <Slider
          label={t("Ширина текста")}
          value={settings.text_width}
          min={30}
          max={100}
          unit="%"
          onChange={(text_width) => onChange({ text_width })}
        />
        <Slider
          label={t("Высота строки")}
          value={settings.line_height}
          min={1}
          max={2.5}
          step={0.05}
          onChange={(line_height) => onChange({ line_height })}
        />
        <Slider
          label={t("Между буквами")}
          value={settings.letter_spacing}
          min={0}
          max={0.3}
          step={0.01}
          onChange={(letter_spacing) => onChange({ letter_spacing })}
        />
        <Slider
          label={t("Между словами")}
          value={settings.word_spacing}
          min={0}
          max={1}
          step={0.05}
          onChange={(word_spacing) => onChange({ word_spacing })}
        />
        <Choice
          label={t("Шрифт")}
          value={settings.font_family}
          options={FONTS}
          onChange={(font_family) => onChange({ font_family })}
        />
        <ColorInput
          label={t("Цвет текста")}
          value={settings.text_color}
          onChange={(text_color) => onChange({ text_color })}
        />
        <ColorInput
          label={t("Цвет фона")}
          value={settings.background_color}
          onChange={(background_color) => onChange({ background_color })}
        />
        <Slider
          label={t("Непрозрачность фона")}
          value={settings.background_opacity}
          min={0}
          max={100}
          unit="%"
          onChange={(background_opacity) => onChange({ background_opacity })}
        />
      </Section>
      <Section title={t("Строка чтения")}>
        <div className="segmented">
          {LINE_PRESETS.map(({ value, label }) => (
            <button
              key={value}
              type="button"
              className={`segmented__option${settings.reading_line === value ? " segmented__option--active" : ""}`}
              aria-pressed={settings.reading_line === value}
              onClick={() => onChange({ reading_line: value })}
            >
              {t(label)}
            </button>
          ))}
        </div>
        <Slider
          label={t("Положение")}
          value={settings.reading_line}
          min={5}
          max={95}
          unit="%"
          onChange={(reading_line) => onChange({ reading_line })}
        />
        <Choice
          label={t("Указатель")}
          value={settings.pointers}
          options={POINTERS}
          onChange={(pointers) => onChange({ pointers })}
        />
        <ColorInput
          label={t("Цвет указателя")}
          value={settings.pointer_color}
          onChange={(pointer_color) => onChange({ pointer_color })}
        />
        <Toggle
          label={t("Приглушать остальной текст")}
          checked={settings.focus_fade}
          onChange={(focus_fade) => onChange({ focus_fade })}
        />
      </Section>
      <Section title={t("Зеркало и экраны")}>
        <Toggle
          label={t("Отразить по горизонтали")}
          checked={settings.mirror_horizontal}
          onChange={(mirror_horizontal) => onChange({ mirror_horizontal })}
        />
        <Toggle
          label={t("Отразить по вертикали")}
          checked={settings.mirror_vertical}
          onChange={(mirror_vertical) => onChange({ mirror_vertical })}
        />
        {desktop ? (
          <ScreenSection {...props} />
        ) : (
          <Toggle
            label={t("Во весь экран")}
            checked={settings.fullscreen}
            onChange={(fullscreen) => onChange({ fullscreen })}
          />
        )}
      </Section>
      <Section title={t("Старт и конец")}>
        <Toggle
          label={t("Отсчёт перед стартом")}
          checked={settings.countdown_enabled}
          onChange={(countdown_enabled) => onChange({ countdown_enabled })}
        />
        {settings.countdown_enabled && (
          <Slider
            label={t("Отсчёт")}
            value={settings.countdown_seconds}
            min={1}
            max={60}
            unit={t(" с")}
            onChange={(countdown_seconds) => onChange({ countdown_seconds })}
          />
        )}
        <Choice
          label={t("В конце текста")}
          value={settings.at_end}
          options={END_OPTIONS}
          onChange={(at_end) => onChange({ at_end })}
        />
        {settings.at_end === "loop" && (
          <Slider
            label={t("Пауза перед повтором")}
            value={settings.loop_delay}
            min={0}
            max={60}
            unit={t(" с")}
            onChange={(loop_delay) => onChange({ loop_delay })}
          />
        )}
        <Toggle
          label={t("Показывать время")}
          checked={settings.show_timer}
          onChange={(show_timer) => onChange({ show_timer })}
        />
      </Section>
      <Section title={t("Клавиши")}>
        <KeyBindings settings={settings} onChange={onChange} />
      </Section>
    </div>
  );
}
