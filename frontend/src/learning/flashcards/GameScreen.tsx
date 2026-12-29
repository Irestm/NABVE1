import { useCallback } from "react";
import { ArrowLeft, Pause } from "lucide-react";
import {
  PROBLEM_SET_ID,
  getGame,
  pauseGame,
  playAction,
  startGame,
  startProblemWords,
  stopGame,
} from "../../api/flashcards";
import type { Game, GameAction } from "../../api/flashcards";
import { t } from "../../i18n";
import { CardsBoard, MatchBoard, StudyRoundBoard } from "./Boards";
import { FeedbackStrip } from "./FeedbackStrip";
import { GameSummary } from "./GameSummary";
import { ProgressBar } from "./ProgressBar";
import { QuestionCard } from "./QuestionCard";
import { NewDayCard } from "./StreakCard";
import { speakCard } from "./audio";
import { useTask } from "./useTask";

interface GameScreenProps {
  game: Game;
  onChange: (game: Game) => void;
  onExit: () => void;
}

function stageLine(game: Game): string {
  if (game.learn) {
    const { portion, portions, left } = game.learn;
    return t("Порция {portion} из {portions}, осталось слов: {left}", { portion, portions, left });
  }
  if (game.test) {
    const { position, total } = game.test;
    return t("Вопрос {position} из {total}", { position: Math.min(position + 1, total), total });
  }
  if (game.study) {
    const { phase, matched, total, tasks_left: left } = game.study;
    return phase === "match"
      ? t("Подбор: найдено {matched} из {total}", { matched, total })
      : t("Письменно, осталось заданий: {left}", { left });
  }
  return "";
}

export function GameScreen({ game, onChange, onExit }: GameScreenProps): JSX.Element {
  const { busy, error, run } = useTask();
  const speech = useTask();
  const canPause = game.learn !== null && !game.finished && game.set_id !== PROBLEM_SET_ID;
  const question = game.learn?.question ?? game.test?.question ?? game.study?.question ?? null;
  const { step } = game;

  const act = useCallback(
    (action: GameAction): void => {
      void run(async () => {
        try {
          onChange(await playAction(step, action));
        } catch (failure) {
          const actual = await getGame();
          if (!actual) {
            onExit();
          } else if (actual.step !== step) {
            onChange(actual);
          } else {
            throw failure;
          }
        }
      });
    },
    [onChange, onExit, run, step],
  );

  function speak(cardId: number): void {
    void speech.run(() => speakCard(cardId));
  }

  function leave(work: () => Promise<unknown>): void {
    void run(async () => {
      await work();
      onExit();
    });
  }

  return (
    <div className="ql-screen">
      <div className="ql-learn__top">
        <button
          type="button"
          className="ql-icon-button"
          disabled={busy}
          onClick={() => leave(canPause ? () => pauseGame(step) : stopGame)}
          aria-label={canPause ? t("Сохранить и выйти") : t("Выйти из тренировки")}
        >
          <ArrowLeft size={20} />
        </button>
        <h2 className="ql-learn__title">{game.title}</h2>
        {canPause && (
          <>
            <button
              type="button"
              className="ql-button ql-button--ghost"
              disabled={busy}
              onClick={() => leave(() => pauseGame(step))}
            >
              <Pause size={18} />
              {t("Пауза")}
            </button>
            <button
              type="button"
              className="ql-button ql-button--ghost"
              disabled={busy}
              onClick={() => leave(stopGame)}
            >
              {t("Выйти без сохранения")}
            </button>
          </>
        )}
      </div>

      {!game.finished && (
        <div className="ql-field">
          <ProgressBar percent={game.percent} label={t("Прогресс тренировки")} />
          <span className="ql-muted">{stageLine(game)}</span>
        </div>
      )}

      {game.new_day && <NewDayCard day={game.new_day} />}
      {(error || speech.error) && (
        <p className="ql-error" role="alert">
          {error || speech.error}
        </p>
      )}
      {game.feedback && !question?.mistake && (
        <FeedbackStrip
          key={step}
          feedback={game.feedback}
          mode={game.mode}
          canOverride={game.test?.can_override ?? false}
          busy={busy}
          onOverride={() => act({ action: "override" })}
        />
      )}

      {game.finished ? (
        <GameSummary
          game={game}
          busy={busy}
          onRestart={() => void run(async () => onChange(await startGame(game.variant, game.set_id)))}
          onProblemWords={() => void run(async () => onChange(await startProblemWords()))}
          onExit={() => leave(stopGame)}
        />
      ) : (
        <>
          {question && <QuestionCard question={question} step={step} busy={busy} onAction={act} onSpeak={speak} />}
          {game.cards && <CardsBoard view={game.cards} busy={busy} onAction={act} onSpeak={speak} />}
          {game.match && <MatchBoard view={game.match} busy={busy} onAction={act} />}
          {game.study?.round && <StudyRoundBoard round={game.study.round} busy={busy} onAction={act} />}
        </>
      )}
    </div>
  );
}
