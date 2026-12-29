import { useEffect, useState } from "react";
import type { CSSProperties, DragEvent, KeyboardEvent } from "react";
import { createPortal } from "react-dom";
import { Plus, X } from "lucide-react";
import { listCommandButtons } from "../api/client";
import type { StoredPin } from "../api/quickPanel";
import { useCommandRunner } from "../components/useCommandRunner";
import { useCustomCommandRunner } from "../components/useCustomCommandRunner";
import { t } from "../i18n";
import { isElectron } from "../platform/electronAdapter";
import { PinPicker } from "./PinPicker";
import { featureTitle, keyOf, kindOf, resolveFeature } from "./catalog";
import type { Feature } from "./catalog";
import { useQuickPanel } from "./context";
import "./QuickPanel.css";

const NOTICE_MS = 6000;
const DRAG_TYPE = "application/x-nabve-pin";

interface VisiblePin {
  pin: StoredPin;
  feature: Feature;
}

function visiblePins(pins: StoredPin[]): VisiblePin[] {
  return pins.flatMap((pin) => {
    const feature = resolveFeature(pin);
    return feature && (!feature.desktopOnly || isElectron()) ? [{ pin, feature }] : [];
  });
}

export function QuickPanel(): JSX.Element | null {
  const panel = useQuickPanel();
  const runner = useCommandRunner();
  const custom = useCustomCommandRunner();
  const [picking, setPicking] = useState(false);
  const [dropTarget, setDropTarget] = useState<string | null>(null);
  const [failure, setFailure] = useState("");
  const { resultMessage, resultError, clear } = runner;
  const { clear: clearCustom } = custom;
  const problem = failure || resultError || custom.error;
  const notice = problem || resultMessage || custom.message;

  useEffect(() => {
    if (!notice) {
      return undefined;
    }
    const timer = setTimeout(() => {
      setFailure("");
      clear();
      clearCustom();
    }, NOTICE_MS);
    return () => clearTimeout(timer);
  }, [clear, clearCustom, notice]);

  if (!panel) {
    return null;
  }
  const { pins, error, open, toggle, move } = panel;
  const items = visiblePins(pins ?? []);

  async function runCommand(name: string): Promise<void> {
    try {
      const command = (await listCommandButtons()).find((item) => item.name === name);
      if (command) {
        runner.start(command);
      } else {
        setFailure(t("Эта команда сейчас недоступна."));
      }
    } catch (cause) {
      console.error(`Failed to start the pinned command ${name}:`, cause);
      setFailure(t("Нет связи с ядром ассистента"));
    }
  }

  function activate({ id, title }: StoredPin): void {
    const kind = kindOf(id);
    if (kind === "command" || kind === "custom") {
      setFailure("");
      clear();
      clearCustom();
    }
    if (kind === "command") {
      void runCommand(keyOf(id));
    } else if (kind === "custom") {
      custom.start(keyOf(id), title);
    } else {
      open(id);
    }
  }

  function onKeyDown(event: KeyboardEvent, index: number): void {
    const step = event.key === "ArrowUp" ? -1 : event.key === "ArrowDown" ? 1 : 0;
    const current = items[index];
    const neighbour = items[index + step];
    if (event.altKey && step !== 0 && current && neighbour) {
      event.preventDefault();
      move(current.pin.id, neighbour.pin.id);
    }
  }

  function onDrop(event: DragEvent, id: string): void {
    event.preventDefault();
    setDropTarget(null);
    move(event.dataTransfer.getData(DRAG_TYPE), id);
  }

  return (
    <section className="quick-panel" aria-label={t("Быстрый доступ")}>
      <div className="quick-panel__head">
        <span className="quick-panel__title">{t("Быстрый доступ")}</span>
        <button
          type="button"
          className="quick-panel__add"
          disabled={!pins}
          aria-label={t("Добавить в быстрый доступ")}
          title={t("Добавить в быстрый доступ")}
          onClick={() => setPicking(true)}
        >
          <Plus size={16} />
        </button>
      </div>

      {pins && items.length === 0 && (
        <p className="quick-panel__hint">{t("Нажмите «+», чтобы закрепить игру, команду или любой раздел.")}</p>
      )}
      {error && (
        <p className="quick-panel__hint quick-panel__hint--bad" role="alert">
          {error}
        </p>
      )}

      <ul className="quick-panel__list">
        {items.map(({ pin, feature }, index) => {
          const title = featureTitle(feature);
          return (
            <li
              key={pin.id}
              className={`quick-panel__item${dropTarget === pin.id ? " quick-panel__item--drop" : ""}`}
              draggable
              onDragStart={(event) => {
                event.dataTransfer.setData(DRAG_TYPE, pin.id);
                event.dataTransfer.effectAllowed = "move";
              }}
              onDragOver={(event) => {
                if (event.dataTransfer.types.includes(DRAG_TYPE)) {
                  event.preventDefault();
                  setDropTarget(pin.id);
                }
              }}
              onDragLeave={() => setDropTarget(null)}
              onDragEnd={() => setDropTarget(null)}
              onDrop={(event) => onDrop(event, pin.id)}
            >
              <button
                type="button"
                className="sidebar__item quick-panel__open"
                style={{ "--item-accent": feature.color } as CSSProperties}
                title={title}
                onClick={() => activate(pin)}
                onKeyDown={(event) => onKeyDown(event, index)}
              >
                <span className="sidebar__item-icon" aria-hidden="true">
                  <feature.Icon size={18} />
                </span>
                <span className="sidebar__item-label">{title}</span>
              </button>
              <button
                type="button"
                className="quick-panel__remove"
                aria-label={t("Убрать из быстрого доступа: {title}", { title })}
                title={t("Убрать")}
                onClick={() => toggle(pin)}
              >
                <X size={14} />
              </button>
            </li>
          );
        })}
      </ul>

      {picking && <PinPicker onClose={() => setPicking(false)} />}
      {runner.dialog}
      {custom.dialog}
      {notice &&
        createPortal(
          <p className={`quick-panel__notice${problem ? " quick-panel__notice--bad" : ""}`} role="status">
            {notice}
          </p>,
          document.body,
        )}
    </section>
  );
}
