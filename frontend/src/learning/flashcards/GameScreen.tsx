import { useCallback } from "react";
import { Pause } from "lucide-react";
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
import { Avatar } from "./Avatar";
import { CardsBoard, MatchBoard, StudyRoundBoard } from "./Boards";
import { ChatHeader } from "./ChatHeader";
import { FeedbackStrip } from "./FeedbackStrip";
import { GameSummary } from "./GameSummary";
import { ProgressBar } from "./ProgressBar";
import { QuestionCard } from "./QuestionCard";
import { NewDayCard } from "./StreakCard";
import { speakCard } from "./audio";
import { useTask } from "../../hooks/useTask";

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
    <div className="ql-window">
      <ChatHeader
        title={game.title}
        subtitle={game.finished ? "" : stageLine(game)}
        avatar={
          game.set_id === PROBLEM_SET_ID ? (
            <Avatar seed={1} title="" symbol="❗" />
          ) : (
            <Avatar seed={game.set_id} title={game.title} />
          )
        }
        backLabel={canPause ? t("Сохранить и выйти") : t("Выйти из тренировки")}
        backDisabled={busy}
        onBack={() => leave(canPause ? () => pauseGame(step) : stopGame)}
      >
        {canPause && (
          <>
            <button type="button" className="ql-button" disabled={busy} onClick={() => leave(() => pauseGame(step))}>
              <Pause size={18} />
              {t("Пауза")}
            </button>
            <button type="button" className="ql-button" disabled={busy} onClick={() => leave(stopGame)}>
              {t("Выйти без сохранения")}
            </button>
          </>
        )}
      </ChatHeader>
      {!game.finished && <ProgressBar percent={game.percent} label={t("Прогресс тренировки")} />}

      <div className="ql-chat">
        {game.new_day && <NewDayCard day={game.new_day} />}
        {(error || speech.error) && (
          <p className="ql-service ql-service--bad" role="alert">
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
    </div>
  );
}
