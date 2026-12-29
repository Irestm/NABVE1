import type { Feedback, Game } from "../../api/flashcards";
import { t } from "../../i18n";

interface FeedbackStripProps {
  feedback: Feedback;
  mode: Game["mode"];
  canOverride: boolean;
  busy: boolean;
  onOverride: () => void;
}

function headline(feedback: Feedback, mode: Game["mode"]): string {
  if (feedback.verdict === "accepted") {
    return t("Засчитано");
  }
  if (feedback.pairs.length > 0) {
    const right = feedback.pairs.filter((pair) => pair.correct).length;
    return t("Верных пар: {right} из {total}", { right, total: feedback.pairs.length });
  }
  if (feedback.verdict === "correct") {
    return t("Верно!");
  }
  return mode === "match" ? t("Это не пара") : t("Неправильно");
}

export function FeedbackStrip({ feedback, mode, canOverride, busy, onOverride }: FeedbackStripProps): JSX.Element {
  const wrong = feedback.verdict === "wrong";
  const missed = feedback.pairs.filter((pair) => !pair.correct);
  return (
    <div className={`ql-strip ${wrong ? "ql-strip--bad" : "ql-strip--good"}`} role="status">
      <strong>{headline(feedback, mode)}</strong>
      {feedback.also.length > 0 && <span>{t("Ещё варианты: {variants}", { variants: feedback.also.join(", ") })}</span>}
      {wrong && feedback.word && (
        <span>
          {feedback.word.term} — {feedback.word.definition}
        </span>
      )}
      {missed.map(({ word }) => (
        <span key={word.id}>
          {word.term} — {word.definition}
        </span>
      ))}
      {feedback.streak !== null && <span>🔥 {t("Подряд верно: {count}", { count: feedback.streak })}</span>}
      {feedback.stage_passed && <span>{t("Заучивание пройдено, теперь подбор.")}</span>}
      {canOverride && (
        <button type="button" className="ql-button ql-button--ghost ql-button--small" disabled={busy} onClick={onOverride}>
          {t("Я ответил правильно")}
        </button>
      )}
    </div>
  );
}
