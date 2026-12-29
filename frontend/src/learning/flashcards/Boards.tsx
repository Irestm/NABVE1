import { useEffect } from "react";
import { ArrowLeft, ArrowRight, Check, RotateCw, Volume2 } from "lucide-react";
import type { Game, GameAction } from "../../api/flashcards";
import { t } from "../../i18n";
import { isGameShortcut } from "./shortcuts";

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
      if (action && isGameShortcut(event)) {
        event.preventDefault();
        onAction({ action });
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onAction]);

  return (
    <div className="ql-message">
      <button
        type="button"
        className="ql-bubble ql-flashcard"
        onClick={() => onAction({ action: "flip" })}
        aria-label={t("Перевернуть карточку")}
      >
        <span className="ql-bubble__name">{view.flipped ? t("Перевод") : t("Слово")}</span>
        <span className="ql-prompt" aria-live="polite">
          {view.flipped ? view.word.definition : view.word.term}
        </span>
        <span className="ql-flashcard__foot">
          <RotateCw size={16} aria-hidden="true" />
          {view.position} / {view.total}
        </span>
      </button>
      <div className="ql-key-row">
        <button
          type="button"
          className="ql-key"
          disabled={busy}
          onClick={() => onAction({ action: "prev" })}
          aria-label={t("Предыдущая карточка")}
        >
          <ArrowLeft size={20} />
        </button>
        <button type="button" className="ql-key" onClick={() => onSpeak(view.word.id)} aria-label={t("Озвучить")}>
          <Volume2 size={20} />
        </button>
        <button
          type="button"
          className="ql-key"
          disabled={busy}
          onClick={() => onAction({ action: "next" })}
          aria-label={t("Следующая карточка")}
        >
          <ArrowRight size={20} />
        </button>
      </div>
    </div>
  );
}

interface MatchBoardProps extends BoardProps {
  view: NonNullable<Game["match"]>;
}

export function MatchBoard({ view, busy, onAction }: MatchBoardProps): JSX.Element {
  return (
    <div className="ql-message ql-message--wide">
      <p className="ql-bubble">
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
            className={`ql-key ql-key--tile${tile.selected ? " ql-key--selected" : ""}${tile.done ? " ql-key--done" : ""}`}
            disabled={busy || tile.done}
            aria-pressed={tile.selected}
            onClick={() => onAction({ action: "pick", index })}
          >
            {tile.text}
          </button>
        ))}
      </div>
    </div>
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
    <div className="ql-message ql-message--wide">
      <p className="ql-bubble">{t("Нажмите слово, затем его перевод. Когда все пары готовы — «Проверить».")}</p>
      <div className="ql-pairs">
        {columns.map(({ side, label, items }) => (
          <div key={side} className="ql-pairs__column" role="group" aria-label={label}>
            {items.map((item, index) => {
              const pairNumber = item.pair === null ? null : side === "word" ? index + 1 : item.pair + 1;
              return (
                <button
                  key={index}
                  type="button"
                  className={`ql-key ql-key--option${item.selected ? " ql-key--selected" : ""}${pairNumber ? " ql-key--paired" : ""}`}
                  disabled={busy}
                  aria-pressed={item.selected}
                  onClick={() => onAction({ action: "pick", index, side })}
                >
                  {pairNumber !== null && <span className="ql-key__number">{pairNumber}</span>}
                  {item.text}
                </button>
              );
            })}
          </div>
        ))}
      </div>
      <button
        type="button"
        className="ql-key ql-key--accent"
        disabled={busy || !round.ready}
        onClick={() => onAction({ action: "check" })}
      >
        <Check size={18} />
        {t("Проверить")}
      </button>
    </div>
  );
}
