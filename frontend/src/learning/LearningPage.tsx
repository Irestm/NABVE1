import { useCallback, useEffect, useRef, useState } from "react";
import { PROBLEM_SET_ID, getGame, getOverview, resumeGame, startGame } from "../api/flashcards";
import type { Game, Overview } from "../api/flashcards";
import { t } from "../i18n";
import { GameScreen } from "./flashcards/GameScreen";
import { LibraryScreen } from "./flashcards/LibraryScreen";
import { SetScreen } from "./flashcards/SetScreen";
import { GENERAL_TRAINING } from "../quickPanel/catalog";
import { usePinTarget, useSyncPins } from "../quickPanel/context";
import { useTask } from "../hooks/useTask";
import "./LearningPage.css";

export function LearningPage(): JSX.Element {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [game, setGame] = useState<Game | null>(null);
  const [playing, setPlaying] = useState(false);
  const [setId, setSetId] = useState<number | null>(null);
  const { busy, error, run } = useTask();
  const startedGames = useRef(0);
  const visitedViews = useRef(0);

  const reload = useCallback(async (): Promise<void> => {
    const known = startedGames.current;
    const [nextOverview, nextGame] = await Promise.all([getOverview(), getGame()]);
    setOverview(nextOverview);
    if (startedGames.current === known) {
      setGame(nextGame && !nextGame.finished ? nextGame : null);
    }
  }, []);

  useEffect(() => {
    void run(reload);
  }, [reload, run]);

  const openView = useCallback((nextSetId: number | null): void => {
    visitedViews.current += 1;
    setSetId(nextSetId);
  }, []);

  function enterGame(): void {
    startedGames.current += 1;
    setPlaying(true);
  }

  function play(load: () => Promise<Game>): void {
    void run(async () => {
      const view = visitedViews.current;
      const loaded = await load();
      startedGames.current += 1;
      setGame(loaded);
      if (visitedViews.current === view) {
        setPlaying(true);
      }
    });
  }

  const leaveGame = useCallback((): void => {
    setPlaying(false);
    setGame(null);
    void reload().catch((failure: unknown) => console.error("Failed to refresh the flashcard sets:", failure));
  }, [reload]);

  usePinTarget("set:", (key) => {
    if (playing) {
      leaveGame();
    }
    openView(Number(key));
  });
  usePinTarget(
    GENERAL_TRAINING.id,
    () => {
      openView(null);
      if (game?.variant === "general" && !game.finished) {
        enterGame();
      } else {
        startGeneral();
      }
    },
    overview !== null && !busy,
  );
  useSyncPins("set", overview?.sets);

  function startGeneral(): void {
    play(() => startGame("general", PROBLEM_SET_ID));
  }

  function showLibrary(): void {
    openView(null);
    void run(reload);
  }

  function content(): JSX.Element | null {
    if (playing && game) {
      return <GameScreen game={game} onChange={setGame} onExit={leaveGame} />;
    }
    if (!overview) {
      return error ? (
        <button type="button" className="ql-button ql-button--primary" onClick={() => void run(reload)}>
          {t("Повторить")}
        </button>
      ) : (
        <p className="ql-empty ql-muted">{t("Загрузка…")}</p>
      );
    }
    if (setId !== null) {
      return (
        <SetScreen
          key={setId}
          setId={setId}
          languages={overview.voice_languages}
          starting={busy}
          onBack={showLibrary}
          onStart={(mode) => play(() => startGame(mode, setId))}
          onResume={() => play(() => resumeGame(setId))}
        />
      );
    }
    return (
      <LibraryScreen
        overview={overview}
        activeGame={game}
        onOpenSet={openView}
        onContinue={enterGame}
        onStartGeneral={startGeneral}
        onChanged={() => void run(reload)}
      />
    );
  }

  return (
    <div className="ql">
      {error && (
        <p className="ql-error" role="alert">
          {error}
        </p>
      )}
      {content()}
    </div>
  );
}
