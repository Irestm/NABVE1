import { useEffect, useMemo, useState } from "react";
import type { CSSProperties } from "react";
import { createPortal } from "react-dom";
import { Check, Plus, X } from "lucide-react";
import { listCommandButtons, listCustomCommands } from "../api/client";
import { getOverview } from "../api/flashcards";
import type { StoredPin } from "../api/quickPanel";
import { listScripts } from "../api/teleprompter";
import { t } from "../i18n";
import { isElectron } from "../platform/electronAdapter";
import {
  CARDS,
  GAMES,
  GENERAL_TRAINING,
  INTEGRATIONS,
  PAGES,
  PROBLEM_WORDS,
  SETTINGS,
  TOOLS,
  customPin,
  featureTitle,
  resolveFeature,
  toPin,
} from "./catalog";
import type { Feature } from "./catalog";
import { useQuickPanel } from "./context";

const STOPWATCH_COMMAND = "toggle_stopwatch";

interface DynamicPins {
  commands: StoredPin[];
  sets: StoredPin[];
  scripts: StoredPin[];
  custom: StoredPin[];
  incomplete: boolean;
}

interface Choice {
  pin: StoredPin;
  feature: Feature;
  title: string;
}

const NOTHING_LOADED: DynamicPins = { commands: [], sets: [], scripts: [], custom: [], incomplete: false };

function valueOf<T>(result: PromiseSettledResult<T[]>): T[] {
  if (result.status === "fulfilled") {
    return result.value;
  }
  console.error("Failed to load a part of the quick panel choices:", result.reason);
  return [];
}

async function loadDynamicPins(): Promise<DynamicPins> {
  const [commands, sets, scripts, custom] = await Promise.allSettled([
    listCommandButtons(),
    getOverview().then((overview) => overview.sets),
    listScripts(),
    listCustomCommands(),
  ]);
  return {
    commands: valueOf(commands)
      .filter((item) => item.name !== STOPWATCH_COMMAND)
      .map((item) => ({ id: `command:${item.name}`, title: item.label, icon: item.icon })),
    sets: valueOf(sets).map((item) => ({ id: `set:${item.id}`, title: item.title, icon: null })),
    scripts: valueOf(scripts).map((item) => ({ id: `script:${item.id}`, title: item.title, icon: null })),
    custom: valueOf(custom).map(customPin),
    incomplete: [commands, sets, scripts, custom].some((result) => result.status === "rejected"),
  };
}

function toChoices(pins: StoredPin[]): Choice[] {
  return pins.flatMap((pin) => {
    const feature = resolveFeature(pin);
    return feature && (!feature.desktopOnly || isElectron()) ? [{ pin, feature, title: featureTitle(feature) }] : [];
  });
}

export function PinPicker({ onClose }: { onClose: () => void }): JSX.Element {
  const panel = useQuickPanel();
  const [dynamic, setDynamic] = useState<DynamicPins>(NOTHING_LOADED);
  const [query, setQuery] = useState("");
  const pinned = new Set(panel?.pins?.map((pin) => pin.id));

  useEffect(() => {
    let cancelled = false;
    void loadDynamicPins().then((loaded) => {
      if (!cancelled) {
        setDynamic(loaded);
      }
    });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    function onKeyDown(event: globalThis.KeyboardEvent): void {
      if (event.key === "Escape") {
        onClose();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  const groups = useMemo(
    () => [
      { title: t("Игры"), choices: toChoices(GAMES.map(toPin)) },
      { title: t("Разделы"), choices: toChoices(PAGES.map(toPin)) },
      { title: t("Карточки разделов"), choices: toChoices(Object.values(CARDS).map(toPin)) },
      {
        title: t("Команды"),
        choices: toChoices([...Object.values(TOOLS).map(toPin), ...dynamic.commands]),
      },
      { title: t("Мои команды"), choices: toChoices(dynamic.custom) },
      { title: t("Наборы карточек"), choices: toChoices([toPin(PROBLEM_WORDS), toPin(GENERAL_TRAINING), ...dynamic.sets]) },
      { title: t("Тексты суфлёра"), choices: toChoices(dynamic.scripts) },
      { title: t("Интеграции"), choices: toChoices(INTEGRATIONS.map(toPin)) },
      { title: t("Настройки"), choices: toChoices(Object.values(SETTINGS).map(toPin)) },
    ],
    [dynamic],
  );

  const needle = query.trim().toLocaleLowerCase();
  const found = groups
    .map((group) => ({
      ...group,
      choices: group.choices.filter((choice) => choice.title.toLocaleLowerCase().includes(needle)),
    }))
    .filter((group) => group.choices.length > 0);

  return createPortal(
    <div className="pin-picker">
      <div className="pin-picker__backdrop" onClick={onClose} />
      <div className="pin-picker__window" role="dialog" aria-modal="true" aria-label={t("Добавить в быстрый доступ")}>
        <div className="pin-picker__head">
          <h2>{t("Добавить в быстрый доступ")}</h2>
          <button type="button" className="pin-picker__close" onClick={onClose} aria-label={t("Закрыть")}>
            <X size={18} />
          </button>
        </div>
        <input
          type="search"
          autoFocus
          value={query}
          placeholder={t("Найти функцию")}
          aria-label={t("Найти функцию")}
          onChange={(event) => setQuery(event.target.value)}
        />
        {panel?.error && (
          <p className="quick-panel__hint quick-panel__hint--bad" role="alert">
            {panel.error}
          </p>
        )}
        <div className="pin-picker__groups">
          {found.map((group) => (
            <section key={group.title}>
              <h3>{group.title}</h3>
              <div className="pin-picker__grid">
                {group.choices.map(({ pin, feature, title }) => (
                  <button
                    key={pin.id}
                    type="button"
                    className={`pin-picker__choice${pinned.has(pin.id) ? " pin-picker__choice--on" : ""}`}
                    aria-pressed={pinned.has(pin.id)}
                    onClick={() => panel?.toggle(pin)}
                  >
                    <span className="pin-picker__icon" style={{ color: feature.color } as CSSProperties}>
                      <feature.Icon size={18} />
                    </span>
                    <span className="pin-picker__name">{title}</span>
                    {pinned.has(pin.id) ? <Check size={16} /> : <Plus size={16} />}
                  </button>
                ))}
              </div>
            </section>
          ))}
          {found.length === 0 && <p className="quick-panel__hint">{t("Ничего не нашлось.")}</p>}
          {dynamic.incomplete && (
            <p className="quick-panel__hint">{t("Часть списка не загрузилась. Закройте окно и откройте снова.")}</p>
          )}
        </div>
      </div>
    </div>,
    document.body,
  );
}
