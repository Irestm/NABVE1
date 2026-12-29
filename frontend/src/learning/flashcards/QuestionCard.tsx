import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Lightbulb, Volume2, X } from "lucide-react";
import type { GameAction, Question } from "../../api/flashcards";
import { t } from "../../i18n";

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
    <section className="ql-card ql-question ql-question--bad">
      <p className="ql-feedback__title ql-feedback__title--bad" role="status">
        <X size={20} />
        {t("Неправильно")}
      </p>
      <div className="ql-prompt-row">
        <p className="ql-question__prompt">
          {mistake.word.term} — {mistake.word.definition}
        </p>
        <SpeakButton cardId={question.speech_card_id} onSpeak={onSpeak} />
      </div>
      {mistake.given !== null && (
        <p className="ql-answer ql-answer--bad">{t("Ваш ответ: {answer}", { answer: mistake.given })}</p>
      )}
      <p className="ql-answer ql-answer--good">{t("Правильно: {answer}", { answer: mistake.expected })}</p>
      <div className="ql-row">
        <button
          type="button"
          className="ql-button ql-button--primary"
          disabled={busy}
          autoFocus
          onClick={() => onAction({ action: "continue" })}
        >
          {t("Далее")}
        </button>
        {mistake.disputable && (
          <button
            type="button"
            className="ql-button ql-button--ghost"
            disabled={busy}
            onClick={() => onAction({ action: "override" })}
          >
            {t("Я ответил правильно")}
          </button>
        )}
      </div>
    </section>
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
      if (!event.repeat && Number.isInteger(index) && index >= 0 && index < choices) {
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
    <section className="ql-card ql-question">
      <p className="ql-muted">{questionTask(question)}</p>
      <div className="ql-prompt-row">
        <p className="ql-question__prompt">{question.prompt}</p>
        <SpeakButton cardId={question.speech_card_id} onSpeak={onSpeak} />
      </div>
      {question.kind === "choice" ? (
        <div className="ql-options__grid">
          {question.options.map((option, index) => (
            <button
              key={option}
              type="button"
              className="ql-option"
              disabled={busy}
              onClick={() => onAction({ action: "choose", index })}
            >
              <span className="ql-option__key" aria-hidden="true">
                {index + 1}
              </span>
              {option}
            </button>
          ))}
        </div>
      ) : (
        <form className="ql-input-row" onSubmit={submit}>
          <input
            ref={inputRef}
            className="ql-input"
            value={typed}
            maxLength={1000}
            autoComplete="off"
            spellCheck={false}
            aria-label={t("Ваш ответ")}
            onChange={(event) => setTyped(event.target.value)}
          />
          <button type="submit" className="ql-button ql-button--primary" disabled={busy || !typed.trim()}>
            {t("Проверить")}
          </button>
        </form>
      )}
      {question.hint && <p className="ql-muted">{t("Начинается на «{hint}»", { hint: question.hint })}</p>}
      <div className="ql-row">
        <button
          type="button"
          className="ql-button ql-button--ghost"
          disabled={busy}
          onClick={() => {
            setTyped("");
            onAction({ action: "dont_know" });
          }}
        >
          {t("Не знаю")}
        </button>
        {question.hint_available && (
          <button
            type="button"
            className="ql-button ql-button--ghost"
            disabled={busy}
            onClick={() => onAction({ action: "hint" })}
          >
            <Lightbulb size={18} />
            {t("Подсказка")}
          </button>
        )}
      </div>
    </section>
  );
}
