import { useEffect, useRef, useState } from "react";
import {
  cancelTuning,
  finishTuning,
  getTuningState,
  resetTuning,
  savePersonalWords,
  sendTuningSample,
  startTuning,
} from "../api/voiceTuning";
import type { TuningLanguage, TuningSample, TuningState } from "../api/voiceTuning";
import { useOneShotRecording } from "../hooks/useOneShotRecording";
import { interfaceLanguage, interfaceLocale, phrase, t } from "../i18n";
import type { Phrase } from "../i18n";
import "./VoiceTuningSection.css";

const POLL_INTERVAL_MS = 1000;

const LANGUAGE_NAMES: Record<TuningLanguage, Phrase> = {
  ru: phrase("русский"),
  uk: phrase("украинский"),
  en: phrase("английский"),
};

interface Session {
  phrases: string[];
  index: number;
  recorded: ReadonlySet<number>;
  sample: TuningSample | null;
}

function isTuningLanguage(value: string | null): value is TuningLanguage {
  return value === "ru" || value === "uk" || value === "en";
}

function splitWords(text: string): string[] {
  return text
    .split(/[,\n]/)
    .map((word) => word.trim())
    .filter(Boolean);
}

function SampleFeedback({ sample }: { sample: TuningSample }): JSX.Element {
  if (sample.problem === "quiet") {
    return <p className="status-error">{t("Вас почти не слышно. Скажите громче или поднесите микрофон ближе.")}</p>;
  }
  return (
    <>
      <p className={sample.correct ? "settings-panel__success" : "status-detail"}>
        {sample.correct ? t("Услышано верно") : t("Услышано: «{heard}»", { heard: sample.heard })}
      </p>
      {sample.problem === "clipped" && (
        <p className="status-detail">{t("Звук перегружен. Лучше говорить чуть дальше от микрофона.")}</p>
      )}
    </>
  );
}

function TuningResult({ outcome }: { outcome: NonNullable<TuningState["outcome"]> }): JSX.Element {
  return (
    <div className="voice-tuning__card" role="status">
      <p className="voice-tuning__score">
        {outcome.before === outcome.after
          ? t("Верно распознано слов: {after}%", { after: outcome.after })
          : t("Верно распознано слов: {after}% (было {before}%)", { after: outcome.after, before: outcome.before })}
      </p>
      <p className="status-detail">
        {outcome.before === outcome.after
          ? t("Прежние настройки уже подходят вашему голосу лучше всего.")
          : t("Лучшие настройки для вашего голоса сохранены и уже работают.")}
      </p>
      {outcome.large_model && <p className="status-detail">{t("Выбрана более точная модель.")}</p>}
      {outcome.missed.length > 0 && (
        <>
          <p className="status-detail">{t("Всё ещё слышится неточно:")}</p>
          <ul className="voice-tuning__missed">
            {outcome.missed.map((missed) => (
              <li key={missed.phrase}>
                {missed.phrase} → <span>{missed.heard || "—"}</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

export function VoiceTuningSection({ language }: { language: string | null }): JSX.Element {
  const tuningLanguage: TuningLanguage = isTuningLanguage(language) ? language : interfaceLanguage();
  const [state, setState] = useState<TuningState | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [checking, setChecking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [largeModel, setLargeModel] = useState(false);
  const [words, setWords] = useState("");
  const [wordsSaved, setWordsSaved] = useState(false);
  const [error, setError] = useState("");
  const indexRef = useRef(0);
  const recordingsHeldRef = useRef(false);
  const running = state?.status === "running";

  useEffect(() => {
    recordingsHeldRef.current = session !== null && !running;
  }, [session, running]);

  useEffect(() => {
    let cancelled = false;
    getTuningState()
      .then((next) => {
        if (!cancelled) {
          setState(next);
          setWords(next.profile.words.join(", "));
        }
      })
      .catch((err) => {
        console.error("Failed to load the voice tuning:", err);
        if (!cancelled) {
          setError(t("Не удалось загрузить настройку голоса."));
        }
      });
    return () => {
      cancelled = true;
      if (recordingsHeldRef.current) {
        cancelTuning().catch((err) => console.error("Failed to cancel the voice tuning:", err));
      }
    };
  }, []);

  function showProgress(next: TuningState): void {
    setState(next);
    if (next.status === "done") {
      setSession(null);
    }
  }

  useEffect(() => {
    if (!running) {
      return;
    }
    const timer = window.setInterval(() => {
      getTuningState()
        .then((next) => {
          showProgress(next);
        })
        .catch((err) => console.error("Failed to poll the voice tuning:", err));
    }, POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [running]);

  async function attempt(action: () => Promise<void>, failure: Phrase): Promise<void> {
    setError("");
    setBusy(true);
    try {
      await action();
    } catch (err) {
      console.error("Voice tuning request failed:", err);
      setError(t(failure));
    } finally {
      setBusy(false);
    }
  }

  async function checkRecording(audio: Blob): Promise<void> {
    const index = indexRef.current;
    setChecking(true);
    try {
      const sample = await sendTuningSample(index, audio);
      setSession((current) =>
        current && {
          ...current,
          sample,
          recorded: sample.problem === "quiet" ? current.recorded : new Set([...current.recorded, index]),
        },
      );
    } catch (err) {
      console.error("Failed to check the recording:", err);
      setError(t("Не удалось проверить запись. Попробуйте ещё раз."));
    } finally {
      setChecking(false);
    }
  }

  const recorder = useOneShotRecording((audio) => void checkRecording(audio));

  function record(): void {
    setError("");
    recorder.start();
  }

  function goTo(index: number): void {
    indexRef.current = index;
    setSession((current) => current && { ...current, index, sample: null });
  }

  const begin = (): Promise<void> =>
    attempt(async () => {
      const phrases = await startTuning(tuningLanguage);
      indexRef.current = 0;
      setSession({ phrases, index: 0, recorded: new Set(), sample: null });
    }, phrase("Не удалось начать настройку."));

  const cancel = (): Promise<void> =>
    attempt(async () => {
      setState(await cancelTuning());
      setSession(null);
    }, phrase("Не удалось отменить настройку."));

  const finish = (): Promise<void> =>
    attempt(async () => {
      showProgress(await finishTuning(largeModel));
    }, phrase("Не удалось подобрать настройки."));

  const reset = (): Promise<void> =>
    attempt(async () => {
      setState(await resetTuning());
    }, phrase("Не удалось сбросить настройку."));

  const saveWords = (): Promise<void> =>
    attempt(async () => {
      const next = await savePersonalWords(splitWords(words));
      setState(next);
      setWords(next.profile.words.join(", "));
      setWordsSaved(true);
    }, phrase("Не удалось сохранить слова."));

  function renderPhrase(current: Session): JSX.Element {
    const last = current.index === current.phrases.length - 1;
    const accepted = current.recorded.has(current.index);
    const occupied = recorder.recording || checking || busy;
    return (
      <div className="voice-tuning__card">
        <div className="voice-tuning__progress">
          <progress value={current.index} max={current.phrases.length} />
          <span>{t("{current} из {total}", { current: current.index + 1, total: current.phrases.length })}</span>
        </div>
        <p className="voice-tuning__phrase">{current.phrases[current.index]}</p>
        <div aria-live="polite">
          {recorder.recording && <p className="voice-tuning__listening">{t("Говорите, запись остановится сама…")}</p>}
          {checking && <p className="status-detail">{t("Проверяю…")}</p>}
          {!recorder.recording && !checking && current.sample && <SampleFeedback sample={current.sample} />}
        </div>
        <div className="row voice-tuning__actions">
          {accepted && (
            <button type="button" onClick={() => goTo(current.index + 1)} disabled={occupied}>
              {last ? t("К результату") : t("Следующая фраза")}
            </button>
          )}
          <button
            type="button"
            className={accepted ? "voice-tuning__secondary" : ""}
            onClick={record}
            disabled={occupied}
          >
            {current.sample || accepted ? t("Записать ещё раз") : t("Записать")}
          </button>
          {!accepted && (
            <button
              type="button"
              className="voice-tuning__secondary"
              onClick={() => goTo(current.index + 1)}
              disabled={occupied}
            >
              {t("Пропустить")}
            </button>
          )}
          <button type="button" className="voice-tuning__secondary" onClick={() => void cancel()} disabled={occupied}>
            {t("Отмена")}
          </button>
        </div>
      </div>
    );
  }

  function renderFinish(current: Session, minimum: number): JSX.Element {
    const enough = current.recorded.size >= minimum;
    const skipped = current.phrases.findIndex((_text, index) => !current.recorded.has(index));
    return (
      <div className="voice-tuning__card">
        <p className="status-detail">
          {enough
            ? t("Записано фраз: {count}. Осталось сравнить настройки на вашем голосе.", { count: current.recorded.size })
            : t("Записано фраз: {count}, нужно хотя бы {minimum}.", { count: current.recorded.size, minimum })}
        </p>
        {enough && (
          <label className="settings-panel__radio">
            <input type="checkbox" checked={largeModel} onChange={(event) => setLargeModel(event.target.checked)} />
            {t("Проверить и более точную модель (нужна видеокарта NVIDIA, загрузка около 1,6 ГБ)")}
          </label>
        )}
        <div className="row voice-tuning__actions">
          {enough && (
            <button type="button" onClick={() => void finish()} disabled={busy}>
              {t("Подобрать настройки")}
            </button>
          )}
          {skipped >= 0 && (
            <button
              type="button"
              className={enough ? "voice-tuning__secondary" : ""}
              onClick={() => goTo(skipped)}
              disabled={busy}
            >
              {t("К пропущенным фразам")}
            </button>
          )}
          <button type="button" className="voice-tuning__secondary" onClick={() => void cancel()} disabled={busy}>
            {t("Отмена")}
          </button>
        </div>
      </div>
    );
  }

  function renderIdle(current: TuningState): JSX.Element {
    const tuned = current.profile.languages?.[tuningLanguage];
    return (
      <>
        {current.outcome && <TuningResult outcome={current.outcome} />}
        {!current.outcome && tuned && (
          <p className="status-detail">
            {t("Настроено {date}: верно распознаётся {after}% слов.", {
              date: new Date(tuned.tuned_at).toLocaleDateString(interfaceLocale()),
              after: tuned.accuracy_after,
            })}
          </p>
        )}
        <div className="row">
          <button type="button" onClick={() => void begin()} disabled={busy}>
            {tuned ? t("Настроить заново") : t("Начать настройку")}
          </button>
          {Object.keys(current.profile.languages ?? {}).length > 0 && (
            <button type="button" className="voice-tuning__secondary" onClick={() => void reset()} disabled={busy}>
              {t("Сбросить настройку")}
            </button>
          )}
        </div>
      </>
    );
  }

  return (
    <div className="settings-panel__field voice-tuning">
      <span className="settings-panel__label">{t("Настройка под ваш голос")}</span>
      <p className="status-detail">
        {t("Прочитайте вслух 12 коротких фраз, и приложение подберёт распознавание, которое понимает вас лучше. Записи остаются на этом компьютере и удаляются после настройки.")}
      </p>
      <p className="status-detail">{t("Язык настройки: {language}", { language: t(LANGUAGE_NAMES[tuningLanguage]) })}</p>
      {(error || recorder.error) && <p className="status-error">{error || recorder.error}</p>}
      {state?.status === "failed" && <p className="status-error">{t("Не удалось подобрать настройки.")}</p>}
      {running ? (
        <div className="voice-tuning__card" role="status">
          <progress />
          <p className="status-detail">{t("Сравниваю настройки на ваших записях…")}</p>
        </div>
      ) : (
        state &&
        (session === null
          ? renderIdle(state)
          : session.index < session.phrases.length
            ? renderPhrase(session)
            : renderFinish(session, state.min_samples))
      )}

      {state && (
        <form
          className="voice-tuning__words"
          onSubmit={(event) => {
            event.preventDefault();
            void saveWords();
          }}
        >
          <label className="settings-panel__label" htmlFor="voice-tuning-words">
            {t("Имена и названия, которые ассистент слышит неверно")}
          </label>
          <div className="row">
            <input
              id="voice-tuning-words"
              type="text"
              value={words}
              placeholder={t("Через запятую, например: Ирина, PyCharm")}
              onChange={(event) => {
                setWords(event.target.value);
                setWordsSaved(false);
              }}
            />
            <button type="submit" disabled={busy || running}>
              {t("Сохранить")}
            </button>
          </div>
          {wordsSaved && <p className="settings-panel__success">{t("Сохранено.")}</p>}
        </form>
      )}
    </div>
  );
}
