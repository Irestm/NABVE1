import type { Game, Word } from "../../api/flashcards";
import { phrase, t } from "../../i18n";
import type { Phrase } from "../../i18n";

interface GameSummaryProps {
  game: Game;
  busy: boolean;
  onRestart: () => void;
  onProblemWords: () => void;
  onExit: () => void;
}

const VERDICTS: Record<NonNullable<NonNullable<Game["test"]>["verdict"]>, Phrase> = {
  perfect: phrase("Молодец! Ни одной ошибки."),
  one_mistake: phrase("Молодец! Всего одна ошибка."),
  revise: phrase("Хорошо, но эти слова стоит доучить."),
  failed: phrase("Можно не больше 4 ошибок. Повторите эти слова и попробуйте ещё раз."),
};

function WordList({ words }: { words: Word[] }): JSX.Element {
  return (
    <ul className="ql-term-list">
      {words.map((word) => (
        <li key={word.id} className="ql-term ql-term--plain">
          <span className="ql-term__word">{word.term}</span>
          <span className="ql-term__definition">{word.definition}</span>
        </li>
      ))}
    </ul>
  );
}

function Results({ game }: { game: Game }): JSX.Element | null {
  if (game.test) {
    return (
      <>
        <p className="ql-summary__stat">
          {t("Верно: {score} из {total}", { score: game.test.score, total: game.test.total })}
        </p>
        {game.test.verdict && <p>{t(VERDICTS[game.test.verdict])}</p>}
        {game.test.missed.length > 0 && <WordList words={game.test.missed} />}
      </>
    );
  }
  if (game.match) {
    return (
      <p className="ql-summary__stat">
        {t("Время: {seconds} с. Ошибок: {mistakes}", {
          seconds: game.match.seconds ?? 0,
          mistakes: game.match.mistakes,
        })}
      </p>
    );
  }
  if (game.study) {
    const { total, missed, right, wrong, write_total: written } = game.study;
    return (
      <>
        <p className="ql-summary__stat">
          {t("Слов: {total}, с первого раза: {first}", { total, first: total - missed })}
        </p>
        {written > 0 && <p>{t("Письменно: верно {right}, ошибок {wrong}", { right, wrong })}</p>}
        {game.variant === "general" && missed > 0 && (
          <p className="ql-muted">{t("Слова с ошибками уже в «Проблемных словах».")}</p>
        )}
      </>
    );
  }
  if (game.learn) {
    const { words, right, wrong, problem_words: problemWords } = game.learn;
    return (
      <>
        <p className="ql-summary__stat">
          {t("Слов: {words}, верных ответов: {right}, ошибок: {wrong}", { words, right, wrong })}
        </p>
        {problemWords.length > 0 && (
          <>
            <h3 className="ql-section-title">{t("Чаще всего ошибались письменно")}</h3>
            <WordList words={problemWords} />
          </>
        )}
      </>
    );
  }
  return null;
}

export function GameSummary({ game, busy, onRestart, onProblemWords, onExit }: GameSummaryProps): JSX.Element {
  const hasProblemWords = (game.learn?.problem_words.length ?? 0) > 0;
  return (
    <section className="ql-card ql-summary">
      <h2 className="ql-summary__title">{game.test?.verdict === "failed" ? t("Тест не сдан") : `${t("Готово")} 🏆`}</h2>
      <Results game={game} />
      <div className="ql-row">
        {hasProblemWords && (
          <button type="button" className="ql-button ql-button--primary" disabled={busy} onClick={onProblemWords}>
            {t("Пройти эти слова")}
          </button>
        )}
        <button
          type="button"
          className={`ql-button ${hasProblemWords ? "ql-button--ghost" : "ql-button--primary"}`}
          onClick={onExit}
        >
          {t("Завершить")}
        </button>
        <button type="button" className="ql-button ql-button--ghost" disabled={busy} onClick={onRestart}>
          {t("Повторить")}
        </button>
      </div>
    </section>
  );
}
