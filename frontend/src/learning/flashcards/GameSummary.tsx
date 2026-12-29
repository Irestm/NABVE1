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
          <span>{word.definition}</span>
        </li>
      ))}
    </ul>
  );
}

function Results({ game }: { game: Game }): JSX.Element | null {
  if (game.test) {
    return (
      <>
        <p>
          {t("Верно: {score} из {total}", { score: game.test.score, total: game.test.total })}
        </p>
        {game.test.verdict && <p>{t(VERDICTS[game.test.verdict])}</p>}
        {game.test.missed.length > 0 && <WordList words={game.test.missed} />}
      </>
    );
  }
  if (game.match) {
    return (
      <p>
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
        <p>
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
        <p>
          {t("Слов: {words}, верных ответов: {right}, ошибок: {wrong}", { words, right, wrong })}
        </p>
        {problemWords.length > 0 && (
          <>
            <strong>{t("Чаще всего ошибались письменно")}</strong>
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
  const failed = game.test?.verdict === "failed";
  return (
    <section className="ql-message">
      {!failed && (
        <p className="ql-sticker" aria-hidden="true">
          🏆
        </p>
      )}
      <div className="ql-bubble">
        <h3 className="ql-section-title">{failed ? t("Тест не сдан") : t("Готово")}</h3>
        <Results game={game} />
      </div>
      {hasProblemWords && (
        <button type="button" className="ql-key ql-key--accent" disabled={busy} onClick={onProblemWords}>
          {t("Пройти эти слова")}
        </button>
      )}
      <div className="ql-key-row">
        <button type="button" className="ql-key" disabled={busy} onClick={onRestart}>
          {t("Повторить")}
        </button>
        <button type="button" className={`ql-key${hasProblemWords ? "" : " ql-key--accent"}`} onClick={onExit}>
          {t("Завершить")}
        </button>
      </div>
    </section>
  );
}
