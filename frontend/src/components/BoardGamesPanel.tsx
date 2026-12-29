import { Fragment, useEffect, useRef, useState } from "react";
import type { MouseEvent } from "react";
import { finishBoardGame, getCurrentBoardGame, playBoardGameMove, startBoardGame } from "../api/client";
import type { BoardGameDifficulty, BoardGameKind, BoardGameState } from "../types";
import { MinesweeperGame } from "./MinesweeperGame";
import { SolitaireGame } from "./SolitaireGame";
import { GAMES, featureTitle, keyOf, toPin } from "../quickPanel/catalog";
import { usePinTarget } from "../quickPanel/context";
import { Pinnable } from "../quickPanel/PinButton";
import "./BoardGamesPanel.css";
import { phrase, t } from "../i18n";
import type { Phrase } from "../i18n";

const KIND_LABEL: Record<BoardGameKind, Phrase> = {
  chess: phrase("Шахматы"),
  checkers: phrase("Шашки"),
};

const DIFFICULTY_OPTIONS: BoardGameDifficulty[] = [
  "very_easy",
  "easy",
  "easy_plus",
  "medium",
  "medium_plus",
  "hard",
  "hard_plus",
  "very_hard",
  "very_hard_plus",
  "impossible",
];

const DIFFICULTY_STORAGE_KEY = "boardGameDifficulty";

function readDifficulty(): BoardGameDifficulty {
  try {
    const stored = window.localStorage.getItem(DIFFICULTY_STORAGE_KEY);
    return DIFFICULTY_OPTIONS.find((option) => option === stored) ?? "medium";
  } catch (error) {
    console.error("Failed to read the stored game difficulty:", error);
    return "medium";
  }
}

const DIFFICULTY_LABEL: Record<BoardGameDifficulty, Phrase> = {
  very_easy: phrase("Очень легко"),
  easy: phrase("Легко"),
  easy_plus: phrase("Чуть выше лёгкого"),
  medium: phrase("Средне"),
  medium_plus: phrase("Чуть выше среднего"),
  hard: phrase("Сложно"),
  hard_plus: phrase("Чуть выше сложного"),
  very_hard: phrase("Очень сложно"),
  very_hard_plus: phrase("На грани невозможного"),
  impossible: phrase("Невозможно"),
};

const DIFFICULTY_CHESS_ELO: Record<BoardGameDifficulty, number> = {
  very_easy: 1320,
  easy: 1500,
  easy_plus: 1650,
  medium: 1800,
  medium_plus: 2000,
  hard: 2200,
  hard_plus: 2450,
  very_hard: 2700,
  very_hard_plus: 2950,
  impossible: 3190,
};

const CHESS_FILES = "abcdefgh";

function squareFromClick(kind: BoardGameKind, svg: SVGSVGElement, clientX: number, clientY: number): string | null {
  const rect = svg.getBoundingClientRect();
  if (rect.width === 0) {
    return null;
  }
  const viewBox = kind === "chess" ? 390 : 400;
  const margin = kind === "chess" ? 15 : 20;
  const squareSize = 45;
  const scale = rect.width / viewBox;
  const x = (clientX - rect.left) / scale;
  const y = (clientY - rect.top) / scale;
  if (x < margin || y < margin || x >= margin + 8 * squareSize || y >= margin + 8 * squareSize) {
    return null;
  }
  const colGrid = Math.floor((x - margin) / squareSize);
  const rowGrid = Math.floor((y - margin) / squareSize);

  if (kind === "chess") {
    return `${CHESS_FILES[colGrid]}${8 - rowGrid}`;
  }

  const evenRow = rowGrid % 2 === 0;
  const isDark = evenRow ? colGrid % 2 === 1 : colGrid % 2 === 0;
  if (!isDark) {
    return null;
  }
  const colInRow = evenRow ? (colGrid - 1) / 2 : colGrid / 2;
  return String(rowGrid * 4 + colInRow + 1);
}

type SquareRect = { leftPct: number; topPct: number; sizePct: number };

function squareRect(kind: BoardGameKind, square: string): SquareRect | null {
  const viewBox = kind === "chess" ? 390 : 400;
  const margin = kind === "chess" ? 15 : 20;
  const squareSize = 45;
  let col: number;
  let row: number;
  if (kind === "chess") {
    const fileIndex = CHESS_FILES.indexOf(square[0] ?? "");
    const rankNumber = Number(square.slice(1));
    if (fileIndex < 0 || Number.isNaN(rankNumber)) {
      return null;
    }
    col = fileIndex;
    row = 8 - rankNumber;
  } else {
    const idx = Number(square) - 1;
    if (Number.isNaN(idx) || idx < 0) {
      return null;
    }
    row = Math.floor(idx / 4);
    const colInRow = idx % 4;
    col = row % 2 === 0 ? colInRow * 2 + 1 : colInRow * 2;
  }
  return {
    leftPct: ((margin + col * squareSize) / viewBox) * 100,
    topPct: ((margin + row * squareSize) / viewBox) * 100,
    sizePct: (squareSize / viewBox) * 100,
  };
}

const CHESS_LIGHT_SQUARE = "#ffce9e";
const CHESS_DARK_SQUARE = "#d18b47";
const CHECKERS_DARK_SQUARE = "#b58863";

function squareColor(kind: BoardGameKind, square: string): string {
  if (kind === "checkers") {
    return CHECKERS_DARK_SQUARE;
  }
  const fileIndex = CHESS_FILES.indexOf(square[0] ?? "");
  const rankNumber = Number(square.slice(1));
  if (fileIndex < 0 || Number.isNaN(rankNumber)) {
    return CHESS_LIGHT_SQUARE;
  }
  const row = 8 - rankNumber;
  return (fileIndex + row) % 2 === 1 ? CHESS_DARK_SQUARE : CHESS_LIGHT_SQUARE;
}

const CHESS_PIECE_GLYPH: Record<string, { white: string; black: string }> = {
  K: { white: "♔", black: "♚" },
  Q: { white: "♕", black: "♛" },
  R: { white: "♖", black: "♜" },
  B: { white: "♗", black: "♝" },
  N: { white: "♘", black: "♞" },
  P: { white: "♙", black: "♟" },
};

function chessPieceGlyph(notation: string, color: "white" | "black"): string {
  const first = notation[0];
  const type = first === "O" ? "K" : "KQRBN".includes(first) ? first : "P";
  return CHESS_PIECE_GLYPH[type][color];
}

function waypointsForMove(kind: BoardGameKind, notation: string, fromSquare: string, toSquare: string): string[] {
  if (kind === "checkers") {
    const nums = notation.match(/\d+/g);
    if (nums && nums.length >= 2) {
      return nums;
    }
  }
  return [fromSquare, toSquare];
}

interface SlideToken {
  id: number;
  legIndex: number;
  color: "white" | "black";
  glyph: string | null;
  capture: boolean;
  fromSquare: string;
  toSquare: string;
  fromRect: SquareRect;
  toRect: SquareRect;
  durationMs: number;
  arrived: boolean;
}

function resultClass(result: string | null): string {
  if (result === "1-0") {
    return "board-games-panel__result--win";
  }
  if (result === "0-1") {
    return "board-games-panel__result--lose";
  }
  return "board-games-panel__result--draw";
}

function resultText(result: string | null): string {
  if (!result) {
    return "";
  }
  if (result === "1-0") {
    return t("Вы выиграли!");
  }
  if (result === "0-1") {
    return t("Победа за движком.");
  }
  return t("Ничья.");
}

export function BoardGamesPanel(): JSX.Element {
  const [solitaireOpen, setSolitaireOpen] = useState(false);
  const [minesweeperOpen, setMinesweeperOpen] = useState(false);
  const [state, setState] = useState<BoardGameState | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [starting, setStarting] = useState<BoardGameKind | null>(null);
  const [movePending, setMovePending] = useState(false);
  const [error, setError] = useState("");
  const [selectedDifficulty, setSelectedDifficulty] = useState<BoardGameDifficulty>(readDifficulty);
  const [selectedOrigin, setSelectedOrigin] = useState<string | null>(null);
  const [moveSeq, setMoveSeq] = useState(0);
  const [invalidSquare, setInvalidSquare] = useState<string | null>(null);
  const invalidFlashTimeout = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [slideTokens, setSlideTokens] = useState<SlideToken[]>([]);
  const nextTokenId = useRef(0);
  const pendingTimeouts = useRef<ReturnType<typeof setTimeout>[]>([]);
  const heldTokenIds = useRef<Set<number>>(new Set());

  function flashInvalid(square: string): void {
    if (invalidFlashTimeout.current) {
      clearTimeout(invalidFlashTimeout.current);
    }
    setInvalidSquare(square);
    invalidFlashTimeout.current = setTimeout(() => setInvalidSquare(null), 450);
  }

  function clearHeldTokens(): void {
    if (heldTokenIds.current.size === 0) {
      return;
    }
    const ids = heldTokenIds.current;
    setSlideTokens((prev) => prev.filter((t) => !ids.has(t.id)));
    heldTokenIds.current = new Set();
  }

  function legDuration(from: SquareRect, to: SquareRect): number {
    const distance = Math.hypot(to.leftPct - from.leftPct, to.topPct - from.topPct);
    return Math.min(420, Math.max(190, 200 + distance * 2.4));
  }

  function animateMove(
    kind: BoardGameKind,
    squares: string[],
    color: "white" | "black",
    glyph: string | null,
    capture: boolean,
    hold: boolean,
    startDelayMs: number,
  ): void {
    const rects = squares.map((sq) => squareRect(kind, sq));
    if (rects.length < 2 || rects.some((r) => r === null)) {
      return;
    }
    const validRects = rects as SquareRect[];
    const id = nextTokenId.current++;
    if (hold) {
      heldTokenIds.current.add(id);
    }

    function runLeg(legIndex: number): void {
      const fromRect = validRects[legIndex];
      const toRect = validRects[legIndex + 1];
      const durationMs = legDuration(fromRect, toRect);
      setSlideTokens((prev) => [
        ...prev.filter((t) => t.id !== id),
        {
          id,
          legIndex,
          color,
          glyph,
          capture,
          fromSquare: squares[legIndex],
          toSquare: squares[legIndex + 1],
          fromRect,
          toRect,
          durationMs,
          arrived: false,
        },
      ]);
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          setSlideTokens((prev) => prev.map((t) => (t.id === id ? { ...t, arrived: true } : t)));
        });
      });
      const isLastLeg = legIndex + 2 >= validRects.length;
      const advanceTimeout = setTimeout(
        () => {
          if (!isLastLeg) {
            runLeg(legIndex + 1);
          } else if (!hold) {
            setSlideTokens((prev) => prev.filter((t) => t.id !== id));
          }
        },
        durationMs + (isLastLeg ? 60 : 90),
      );
      pendingTimeouts.current.push(advanceTimeout);
    }

    const startTimeout = setTimeout(() => runLeg(0), startDelayMs);
    pendingTimeouts.current.push(startTimeout);
  }

  useEffect(() => {
    const timeouts = pendingTimeouts.current;
    return () => {
      if (invalidFlashTimeout.current) {
        clearTimeout(invalidFlashTimeout.current);
      }
      timeouts.forEach(clearTimeout);
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    getCurrentBoardGame()
      .then((current) => {
        if (!cancelled) {
          setState(current);
          setLoaded(true);
        }
      })
      .catch((err) => {
        console.error("Failed to load the current board game:", err);
        if (!cancelled) {
          setLoaded(true);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  function chooseDifficulty(difficulty: BoardGameDifficulty): void {
    setSelectedDifficulty(difficulty);
    try {
      window.localStorage.setItem(DIFFICULTY_STORAGE_KEY, difficulty);
    } catch (error) {
      console.error("Failed to store the game difficulty:", error);
    }
  }

  async function showCurrentGame(): Promise<void> {
    try {
      setState(await getCurrentBoardGame());
      setMoveSeq((n) => n + 1);
    } catch (err) {
      console.error("Failed to load the current board game:", err);
    }
  }

  function openGame(key: string): void {
    setError("");
    setSolitaireOpen(key === "solitaire");
    setMinesweeperOpen(key === "minesweeper");
    if (key === "current") {
      void showCurrentGame();
    } else if (key === "chess" || key === "checkers") {
      if (!state || state.is_over) {
        void handleStart(key);
      } else if (state.kind !== key) {
        setError(t("Сначала закончите текущую партию."));
      }
    }
  }

  usePinTarget("game:", openGame, loaded && starting === null);

  async function handleStart(kind: BoardGameKind): Promise<void> {
    setStarting(kind);
    setError("");
    setSelectedOrigin(null);
    try {
      setState(await startBoardGame(kind, selectedDifficulty));
      setMoveSeq((n) => n + 1);
    } catch (err) {
      console.error(`Failed to start a ${kind} game:`, err);
      setError(t("Не удалось начать игру."));
    } finally {
      setStarting(null);
    }
  }

  async function handleMove(notation: string, fromSquare: string, toSquare: string): Promise<void> {
    if (!state) {
      return;
    }
    const kind = state.kind;
    setMovePending(true);
    setError("");
    setSelectedOrigin(null);
    const playerSquares = waypointsForMove(kind, notation, fromSquare, toSquare);
    const playerGlyph = kind === "chess" ? chessPieceGlyph(notation, "white") : null;
    animateMove(kind, playerSquares, "white", playerGlyph, notation.includes("x"), true, 0);
    try {
      const newState = await playBoardGameMove(notation);
      clearHeldTokens();
      setState(newState);
      setMoveSeq((n) => n + 1);
      if (newState.last_engine_move && newState.last_engine_move_from && newState.last_engine_move_to) {
        const engineSquares = waypointsForMove(
          kind,
          newState.last_engine_move,
          newState.last_engine_move_from,
          newState.last_engine_move_to,
        );
        const engineGlyph = kind === "chess" ? chessPieceGlyph(newState.last_engine_move, "black") : null;
        animateMove(kind, engineSquares, "black", engineGlyph, newState.last_engine_move.includes("x"), false, 120);
      }
    } catch (err) {
      console.error("Failed to play a board game move:", err);
      setError(t("Не удалось сделать ход."));
      clearHeldTokens();
    } finally {
      setMovePending(false);
    }
  }

  function handleBoardClick(event: MouseEvent<HTMLDivElement>): void {
    if (!state || movePending || state.is_over) {
      return;
    }
    const svg = event.currentTarget.querySelector("svg");
    if (!svg) {
      return;
    }
    const square = squareFromClick(state.kind, svg, event.clientX, event.clientY);
    if (!square) {
      return;
    }
    const hasOwnMoves = state.legal_move_squares.some((m) => m.from_square === square);

    if (selectedOrigin === null) {
      if (hasOwnMoves) {
        setSelectedOrigin(square);
      } else {
        flashInvalid(square);
      }
      return;
    }

    if (square === selectedOrigin) {
      setSelectedOrigin(null);
      return;
    }

    const match = state.legal_move_squares.find((m) => m.from_square === selectedOrigin && m.to_square === square);
    if (match) {
      void handleMove(match.label, match.from_square, match.to_square);
      return;
    }

    if (hasOwnMoves) {
      setSelectedOrigin(square);
    } else {
      flashInvalid(square);
    }
  }

  async function handleFinish(): Promise<void> {
    setMovePending(true);
    setError("");
    try {
      await finishBoardGame();
      setState(null);
    } catch (err) {
      console.error("Failed to finish the board game:", err);
      setError(t("Не удалось завершить игру."));
    } finally {
      setMovePending(false);
    }
  }

  if (!loaded) {
    return (
      <div className="board-games-panel">
        <p className="status-detail">{t("Загрузка…")}</p>
      </div>
    );
  }

  if (solitaireOpen) {
    return (
      <div className="board-games-panel">
        <SolitaireGame />
        <button type="button" className="board-games-panel__back" onClick={() => setSolitaireOpen(false)}>
          {t("← Выбрать другую игру")}
        </button>
      </div>
    );
  }

  if (minesweeperOpen) {
    return (
      <div className="board-games-panel">
        <MinesweeperGame />
        <button type="button" className="board-games-panel__back" onClick={() => setMinesweeperOpen(false)}>
          {t("← Выбрать другую игру")}
        </button>
      </div>
    );
  }

  return (
    <div className="board-games-panel">
      {error && <p className="status-error">{error}</p>}

      {!state ? (
        <>
          <p className="status-detail">{t("Сыграйте в шахматы или шашки против движка — голосом или здесь, ходы кликом.")}</p>

          <span className="board-games-panel__label">{t("Сложность: ")}{t(DIFFICULTY_LABEL[selectedDifficulty])}</span>
          <input
            type="range"
            className="board-games-panel__difficulty-slider"
            min={0}
            max={DIFFICULTY_OPTIONS.length - 1}
            step={1}
            value={DIFFICULTY_OPTIONS.indexOf(selectedDifficulty)}
            style={{
              ["--range-fill" as string]: `${(DIFFICULTY_OPTIONS.indexOf(selectedDifficulty) / (DIFFICULTY_OPTIONS.length - 1)) * 100}%`,
            }}
            onChange={(event) => chooseDifficulty(DIFFICULTY_OPTIONS[Number(event.target.value)])}
            disabled={starting !== null}
          />
          <p className="status-detail">
            {t("Шахматы: сила движка растёт с уровнем (ELO). Шашки: растёт глубина поиска движка.")}
          </p>

          <div className="board-games-panel__start-row">
            {GAMES.map((game) => {
              const kind = keyOf(game.id);
              const title = featureTitle(game);
              return (
                <Pinnable key={kind} pin={toPin(game)} title={title}>
                  <button
                    type="button"
                    className={`board-games-panel__start-tile board-games-panel__start-tile--${kind}`}
                    onClick={() => openGame(kind)}
                    disabled={starting !== null}
                  >
                    <game.Icon size={26} />
                    <span>{starting === kind ? "…" : title}</span>
                  </button>
                </Pinnable>
              );
            })}
          </div>
        </>
      ) : (
        <>
          <div className="board-games-panel__board">
            <div className="board-games-panel__board-frame" onClick={handleBoardClick}>
              <div
                key={moveSeq}
                className="board-games-panel__board-svg"
                dangerouslySetInnerHTML={{ __html: state.board_svg }}
              />
              <div className="board-games-panel__board-overlay">
                {slideTokens.map((token) => {
                  const rect = token.arrived ? token.toRect : token.fromRect;
                  const modeClass = token.glyph
                    ? "board-games-panel__slide-token--glyph"
                    : "board-games-panel__slide-token--disc";
                  return (
                    <Fragment key={`${token.id}-${token.legIndex}`}>
                      <div
                        className="board-games-panel__square-mask"
                        style={{
                          left: `${token.fromRect.leftPct}%`,
                          top: `${token.fromRect.topPct}%`,
                          width: `${token.fromRect.sizePct}%`,
                          height: `${token.fromRect.sizePct}%`,
                          background: squareColor(state.kind, token.fromSquare),
                        }}
                      />
                      {!token.arrived && (
                        <div
                          className="board-games-panel__square-mask"
                          style={{
                            left: `${token.toRect.leftPct}%`,
                            top: `${token.toRect.topPct}%`,
                            width: `${token.toRect.sizePct}%`,
                            height: `${token.toRect.sizePct}%`,
                            background: squareColor(state.kind, token.toSquare),
                          }}
                        />
                      )}
                      <div
                        className={`board-games-panel__slide-token board-games-panel__slide-token--${token.color} ${modeClass}`}
                        style={{
                          left: `${rect.leftPct}%`,
                          top: `${rect.topPct}%`,
                          width: `${rect.sizePct}%`,
                          height: `${rect.sizePct}%`,
                          transitionDuration: `${token.durationMs}ms`,
                        }}
                      >
                        {token.glyph && (
                          <span className="board-games-panel__slide-token-glyph">{token.glyph}</span>
                        )}
                      </div>
                      {token.capture && token.arrived && (
                        <div
                          className="board-games-panel__capture-burst"
                          style={{
                            left: `${token.toRect.leftPct}%`,
                            top: `${token.toRect.topPct}%`,
                            width: `${token.toRect.sizePct}%`,
                            height: `${token.toRect.sizePct}%`,
                          }}
                        />
                      )}
                    </Fragment>
                  );
                })}
                {invalidSquare &&
                  (() => {
                    const rect = squareRect(state.kind, invalidSquare);
                    return rect ? (
                      <div
                        className="board-games-panel__square-highlight board-games-panel__square-highlight--invalid"
                        style={{
                          left: `${rect.leftPct}%`,
                          top: `${rect.topPct}%`,
                          width: `${rect.sizePct}%`,
                          height: `${rect.sizePct}%`,
                        }}
                      />
                    ) : null;
                  })()}
                {selectedOrigin &&
                  (() => {
                    const rect = squareRect(state.kind, selectedOrigin);
                    return rect ? (
                      <div
                        className="board-games-panel__square-highlight board-games-panel__square-highlight--origin"
                        style={{
                          left: `${rect.leftPct}%`,
                          top: `${rect.topPct}%`,
                          width: `${rect.sizePct}%`,
                          height: `${rect.sizePct}%`,
                        }}
                      />
                    ) : null;
                  })()}
                {selectedOrigin &&
                  state.legal_move_squares
                    .filter((m) => m.from_square === selectedOrigin)
                    .map((m) => {
                      const rect = squareRect(state.kind, m.to_square);
                      if (!rect) {
                        return null;
                      }
                      return (
                        <div
                          key={m.label}
                          className="board-games-panel__square-highlight board-games-panel__square-highlight--target"
                          style={{
                            left: `${rect.leftPct}%`,
                            top: `${rect.topPct}%`,
                            width: `${rect.sizePct}%`,
                            height: `${rect.sizePct}%`,
                          }}
                        />
                      );
                    })}
              </div>
            </div>
          </div>

          <p className="status-detail">
            {t(KIND_LABEL[state.kind])}
            {state.difficulty && t(" · сложность: {value}", { value: t(DIFFICULTY_LABEL[state.difficulty]) })}
            {state.difficulty && state.kind === "chess" && ` (≈${DIFFICULTY_CHESS_ELO[state.difficulty]} ELO)`}
            {state.last_player_move && t(" · вы: {last_player_move}", { last_player_move: state.last_player_move })}
            {state.last_engine_move && t(" · движок: {last_engine_move}", { last_engine_move: state.last_engine_move })}
          </p>
          {state.is_check && !state.is_over && <p className="status-error">{t("Шах!")}</p>}
          {state.mistake_message && <p className="board-games-panel__mistake">{state.mistake_message}</p>}

          {state.is_over ? (
            <>
              <p className={`board-games-panel__result ${resultClass(state.result)}`}>{resultText(state.result)}</p>
              <div className="board-games-panel__start-row">
                <button type="button" onClick={() => void handleStart(state.kind)} disabled={starting !== null}>
                  {t("Играть ещё раз")}
                </button>
                <button type="button" onClick={() => setState(null)}>
                  {t("Выбрать игру")}
                </button>
              </div>
            </>
          ) : (
            <>
              <p className="board-games-panel__hint">
                {selectedOrigin === null
                  ? t("Нажмите на свою фигуру на доске.")
                  : t("Фигура {selectedOrigin} — нажмите на подсвеченное поле или на неё саму, чтобы отменить.", { selectedOrigin })}
              </p>
              <button
                type="button"
                className="board-games-panel__finish"
                onClick={() => void handleFinish()}
                disabled={movePending}
              >
                {t("Сдаться")}
              </button>
            </>
          )}
        </>
      )}
    </div>
  );
}
