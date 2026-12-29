import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Lightbulb, SendHorizontal, Volume2 } from "lucide-react";
import type { GameAction, Question } from "../../api/flashcards";
import { t } from "../../i18n";
import { isGameShortcut } from "./shortcuts";

interface QuestionCardProps {
  question: Question;
  step: number;
  busy: boolean;
  onAction: (action: GameAction) => void;
  onSpeak: (cardId: number) => void;
}

function questionTask(question: Question): string {
  if (question.kind === "choice") {
    return t("Выберите перевод");
  }
  return question.direction === "term_to_definition" ? t("Напишите перевод") : t("Напишите слово на языке оригинала");
}

function SpeakButton({ cardId, onSpeak }: { cardId: number | null; onSpeak: (cardId: number) => void }): JSX.Element | null {
  if (cardId === null) {
    return null;
  }
  return (
    <button type="button" className="ql-icon-button" onClick={() => onSpeak(cardId)} aria-label={t("Озвучить")}>
      <Volume2 size={20} />
    </button>
  );
}

function MistakePanel({ question, busy, onAction, onSpeak }: Omit<QuestionCardProps, "step">): JSX.Element | null {
  const mistake = question.mistake;
  if (!mistake) {
    return null;
  }
  return (
    <>
      {mistake.given !== null && (
        <div className="ql-message ql-message--out">
          <div className="ql-bubble">
            <span className="ql-bubble__name">{t("Ваш ответ")}</span>
            <p>{mistake.given}</p>
          </div>
        </div>
      )}
      <div className="ql-message">
        <div className="ql-bubble">
          <strong className="ql-bad" role="status">
            {t("Неправильно")}
          </strong>
          <div className="ql-prompt-row">
            <p className="ql-prompt">
              {mistake.word.term} — {mistake.word.definition}
            </p>
            <SpeakButton cardId={question.speech_card_id} onSpeak={onSpeak} />
          </div>
          <p className="ql-quote">{t("Правильно: {answer}", { answer: mistake.expected })}</p>
        </div>
        <button
          type="button"
          className="ql-key ql-key--accent"
          disabled={busy}
          autoFocus
          onClick={() => onAction({ action: "continue" })}
        >
          {t("Далее")}
        </button>
        {mistake.disputable && (
          <button type="button" className="ql-key" disabled={busy} onClick={() => onAction({ action: "override" })}>
            {t("Я ответил правильно")}
          </button>
        )}
      </div>
    </>
  );
}

export function QuestionCard({ question, step, busy, onAction, onSpeak }: QuestionCardProps): JSX.Element {
  const [typed, setTyped] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const answering = question.mistake === null;
  const choices = answering && question.kind === "choice" ? question.options.length : 0;

  useEffect(() => {
    inputRef.current?.focus();
  }, [step]);

  useEffect(() => {
    if (choices === 0) {
      return;
    }
    function onKey(event: KeyboardEvent): void {
      const index = Number(event.key) - 1;
      if (isGameShortcut(event) && Number.isInteger(index) && index >= 0 && index < choices) {
        onAction({ action: "choose", index });
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [choices, onAction]);

  function submit(event: FormEvent): void {
    event.preventDefault();
    if (typed.trim() && !busy) {
      onAction({ action: "answer", text: typed });
      setTyped("");
    }
  }

  if (!answering) {
    return <MistakePanel question={question} busy={busy} onAction={onAction} onSpeak={onSpeak} />;
  }
  return (
    <>
      <div className="ql-message">
        <div className="ql-bubble">
          <span className="ql-bubble__name">{questionTask(question)}</span>
          <div className="ql-prompt-row">
            <p className="ql-prompt">{question.prompt}</p>
            <SpeakButton cardId={question.speech_card_id} onSpeak={onSpeak} />
          </div>
          {question.hint && <p className="ql-quote">{t("Начинается на «{hint}»", { hint: question.hint })}</p>}
        </div>
        {question.kind === "choice" && (
          <div className="ql-keyboard">
            {question.options.map((option, index) => (
              <button
                key={option}
                type="button"
                className="ql-key ql-key--option"
                disabled={busy}
                onClick={() => onAction({ action: "choose", index })}
              >
                <span className="ql-key__number" aria-hidden="true">
                  {index + 1}
                </span>
                {option}
              </button>
            ))}
          </div>
        )}
        <div className="ql-key-row">
          {question.hint_available && (
            <button type="button" className="ql-key" disabled={busy} onClick={() => onAction({ action: "hint" })}>
              <Lightbulb size={18} />
              {t("Подсказка")}
            </button>
          )}
          <button
            type="button"
            className="ql-key"
            disabled={busy}
            onClick={() => {
              setTyped("");
              onAction({ action: "dont_know" });
            }}
          >
            {t("Не знаю")}
          </button>
        </div>
      </div>
      {question.kind === "input" && (
        <form className="ql-composer" onSubmit={submit}>
          <input
            ref={inputRef}
            className="ql-composer__input"
            value={typed}
            maxLength={1000}
            autoComplete="off"
            spellCheck={false}
            placeholder={t("Ваш ответ")}
            aria-label={t("Ваш ответ")}
            onChange={(event) => setTyped(event.target.value)}
          />
          <button
            type="submit"
            className="ql-composer__send"
            disabled={busy || !typed.trim()}
            aria-label={t("Проверить")}
            title={t("Проверить")}
          >
            <SendHorizontal size={22} />
          </button>
        </form>
      )}
    </>
  );
}
