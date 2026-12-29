import { useEffect } from "react";
import { ArrowLeft, ArrowRight, Check, RotateCw, Volume2 } from "lucide-react";
import type { Game, GameAction } from "../../api/flashcards";
import { t } from "../../i18n";

interface BoardProps {
  busy: boolean;
  onAction: (action: GameAction) => void;
}

interface CardsBoardProps extends BoardProps {
  view: NonNullable<Game["cards"]>;
  onSpeak: (cardId: number) => void;
}

const CARD_KEYS: Record<string, GameAction["action"]> = { ArrowLeft: "prev", ArrowRight: "next", ArrowUp: "flip", ArrowDown: "flip" };

export function CardsBoard({ view, busy, onAction, onSpeak }: CardsBoardProps): JSX.Element {
  useEffect(() => {
    function onKey(event: KeyboardEvent): void {
      const action = CARD_KEYS[event.key];
      if (action && !event.repeat) {
        event.preventDefault();
        onAction({ action });
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onAction]);

  return (
    <>
      <button
        type="button"
        className="ql-card ql-flashcard"
        onClick={() => onAction({ action: "flip" })}
        aria-label={t("Перевернуть карточку")}
      >
        <span className="ql-muted">{view.flipped ? t("Перевод") : t("Слово")}</span>
        <span className="ql-question__prompt" aria-live="polite">
          {view.flipped ? view.word.definition : view.word.term}
        </span>
        <RotateCw size={18} aria-hidden="true" />
      </button>
      <div className="ql-row ql-row--center">
        <button
          type="button"
          className="ql-button ql-button--ghost"
          disabled={busy}
          onClick={() => onAction({ action: "prev" })}
          aria-label={t("Предыдущая карточка")}
        >
          <ArrowLeft size={18} />
        </button>
        <span>
          {view.position} / {view.total}
        </span>
        <button
          type="button"
          className="ql-button ql-button--ghost"
          disabled={busy}
          onClick={() => onAction({ action: "next" })}
          aria-label={t("Следующая карточка")}
        >
          <ArrowRight size={18} />
        </button>
        <button type="button" className="ql-icon-button" onClick={() => onSpeak(view.word.id)} aria-label={t("Озвучить")}>
          <Volume2 size={20} />
        </button>
      </div>
    </>
  );
}

interface MatchBoardProps extends BoardProps {
  view: NonNullable<Game["match"]>;
}

export function MatchBoard({ view, busy, onAction }: MatchBoardProps): JSX.Element {
  return (
    <>
      <p className="ql-muted">
        {t("Найдите пары: {done} из {total}. Ошибок: {mistakes}, каждая добавляет секунду.", {
          done: view.pairs_done,
          total: view.pairs_total,
          mistakes: view.mistakes,
        })}
      </p>
      <div className="ql-tiles">
        {view.tiles.map((tile, index) => (
          <button
            key={index}
            type="button"
            className={`ql-tile${tile.selected ? " ql-tile--selected" : ""}${tile.done ? " ql-tile--done" : ""}`}
            disabled={busy || tile.done}
            aria-pressed={tile.selected}
            onClick={() => onAction({ action: "pick", index })}
          >
            {tile.text}
          </button>
        ))}
      </div>
    </>
  );
}

type StudyView = NonNullable<Game["study"]>;

interface StudyRoundBoardProps extends BoardProps {
  round: NonNullable<StudyView["round"]>;
}

export function StudyRoundBoard({ round, busy, onAction }: StudyRoundBoardProps): JSX.Element {
  const columns = [
    { side: "word" as const, label: t("Слова"), items: round.words },
    { side: "translation" as const, label: t("Переводы"), items: round.translations },
  ];
  return (
    <>
      <p className="ql-muted">{t("Нажмите слово, затем его перевод. Когда все пары готовы — «Проверить».")}</p>
      <div className="ql-pairs">
        {columns.map(({ side, label, items }) => (
          <div key={side} className="ql-pairs__column" role="group" aria-label={label}>
            {items.map((item, index) => {
              const pairNumber = item.pair === null ? null : side === "word" ? index + 1 : item.pair + 1;
              return (
                <button
                  key={index}
                  type="button"
                  className={`ql-tile${item.selected ? " ql-tile--selected" : ""}${pairNumber ? " ql-tile--paired" : ""}`}
                  disabled={busy}
                  aria-pressed={item.selected}
                  onClick={() => onAction({ action: "pick", index, side })}
                >
                  {pairNumber !== null && <span className="ql-option__key">{pairNumber}</span>}
                  {item.text}
                </button>
              );
            })}
          </div>
        ))}
      </div>
      <div className="ql-row">
        <button
          type="button"
          className="ql-button ql-button--primary"
          disabled={busy || !round.ready}
          onClick={() => onAction({ action: "check" })}
        >
          <Check size={18} />
          {t("Проверить")}
        </button>
      </div>
    </>
  );
}
