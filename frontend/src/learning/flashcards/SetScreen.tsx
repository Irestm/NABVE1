import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, Check, Plus, Trash2, Volume2 } from "lucide-react";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import { PROBLEM_SET_ID, deleteSet, getSet, setVoiceLanguage } from "../../api/flashcards";
import type { GameMode, SetDetails } from "../../api/flashcards";
import { phrase, t } from "../../i18n";
import type { Phrase } from "../../i18n";
import { Dialog } from "./Dialog";
import { ProgressBar } from "./ProgressBar";
import { AddTermsDialog } from "./SetDialogs";
import { VoiceLanguageSelect } from "./VoiceLanguageSelect";
import { speakCard } from "./audio";
import { useTask } from "./useTask";

interface SetScreenProps {
  setId: number;
  languages: string[];
  starting: boolean;
  onBack: () => void;
  onStart: (mode: GameMode) => void;
  onResume: () => void;
}

interface ModeOption {
  mode: GameMode;
  title: Phrase;
  hint: Phrase;
}

const MODES: ModeOption[] = [
  { mode: "cards", title: phrase("Карточки"), hint: phrase("Листать и переворачивать") },
  { mode: "test", title: phrase("Тест"), hint: phrase("До 20 вопросов, не больше 4 ошибок") },
  { mode: "match", title: phrase("Подбор"), hint: phrase("6 пар на время") },
  { mode: "study", title: phrase("Углублённое изучение"), hint: phrase("Заучивание, подбор и письмо") },
];

const LEARN_MODES: ModeOption[] = [
  {
    mode: "deep",
    title: phrase("Выучить досконально"),
    hint: phrase("По 10 слов: сначала выбор из вариантов, потом письменно. Ошибки возвращаются в конец."),
  },
  { mode: "review", title: phrase("Повторить с вариантами"), hint: phrase("Только слова, которые вы уже проходили.") },
  { mode: "reviewin", title: phrase("Повторить письменно"), hint: phrase("Те же слова, но ответ нужно написать.") },
];

type OpenDialog = "learn" | "add" | "delete" | null;

function ModeButton({
  option,
  disabled,
  onClick,
}: {
  option: ModeOption;
  disabled: boolean;
  onClick: () => void;
}): JSX.Element {
  return (
    <button type="button" className="ql-mode" disabled={disabled} onClick={onClick}>
      <span className="ql-mode__title">{t(option.title)}</span>
      <span className="ql-muted">{t(option.hint)}</span>
    </button>
  );
}

export function SetScreen({ setId, languages, starting, onBack, onStart, onResume }: SetScreenProps): JSX.Element {
  const [details, setDetails] = useState<SetDetails | null>(null);
  const [dialog, setDialog] = useState<OpenDialog>(null);
  const { busy, error, run } = useTask();
  const isProblemSet = setId === PROBLEM_SET_ID;

  const reload = useCallback(async (): Promise<void> => setDetails(await getSet(setId)), [setId]);

  useEffect(() => {
    void run(reload);
  }, [reload, run]);

  const summary = details?.summary;
  const words = details?.words ?? [];
  const locked = starting || words.length === 0;

  return (
    <div className="ql-screen">
      <div className="ql-learn__top">
        <button type="button" className="ql-icon-button" onClick={onBack} aria-label={t("Все наборы")}>
          <ArrowLeft size={20} />
        </button>
        <h2 className="ql-page-title ql-learn__title">{summary?.title ?? ""}</h2>
        {summary && !isProblemSet && (
          <>
            <button type="button" className="ql-button ql-button--ghost" onClick={() => setDialog("add")}>
              <Plus size={18} />
              {t("Добавить слова")}
            </button>
            <button
              type="button"
              className="ql-icon-button"
              onClick={() => setDialog("delete")}
              aria-label={t("Удалить набор")}
            >
              <Trash2 size={18} />
            </button>
          </>
        )}
      </div>

      {error && (
        <p className="ql-error" role="alert">
          {error}
        </p>
      )}
      {!details && !error && <p className="ql-muted">{t("Загрузка…")}</p>}

      {summary && isProblemSet && (
        <p className="ql-muted">
          {t("Сюда сами попадают слова с ошибками из всех наборов. Выученное слово исчезает отсюда.")}
        </p>
      )}

      {summary && !isProblemSet && (
        <section className="ql-card ql-form">
          <div className="ql-row ql-row--spread">
            <strong>{t("Пройдено: {percent}%", { percent: summary.percent })}</strong>
            <span className="ql-muted">
              {t("Заучивание {learn}% · Тест {test}% · Подбор {match}%", { ...details.parts })}
            </span>
          </div>
          <ProgressBar percent={summary.percent} label={t("Прогресс набора")} />
          {summary.paused_percent !== null && (
            <button type="button" className="ql-button ql-button--primary" disabled={starting} onClick={onResume}>
              {t("Продолжить заучивание: {percent}%", { percent: summary.paused_percent })}
            </button>
          )}
        </section>
      )}

      {details && words.length === 0 && (
        <section className="ql-card ql-empty">
          <p className="ql-empty__title">{isProblemSet ? t("Проблемных слов нет") : t("В наборе пока нет слов")}</p>
        </section>
      )}

      {words.length > 0 && (
        <>
          <div className="ql-modes">
            <button type="button" className="ql-mode" disabled={locked} onClick={() => setDialog("learn")}>
              <span className="ql-mode__title">{t("Заучивание")}</span>
              <span className="ql-muted">{t("Выбор из вариантов и письменно")}</span>
            </button>
            {MODES.map((option) => (
              <ModeButton key={option.mode} option={option} disabled={locked} onClick={() => onStart(option.mode)} />
            ))}
          </div>

          <div className="ql-row ql-row--spread">
            <h3 className="ql-section-title">
              {t("Слов: {count}", { count: words.length })}
            </h3>
            {summary && !isProblemSet && (
              <VoiceLanguageSelect
                value={summary.lang}
                languages={languages}
                disabled={busy}
                onChange={(lang) =>
                  void run(async () => {
                    await setVoiceLanguage(setId, lang);
                    await reload();
                  })
                }
              />
            )}
          </div>
          <ul className="ql-term-list">
            {words.map((word) => (
              <li key={word.id} className="ql-term">
                <span className="ql-term__word">{word.term}</span>
                <span className="ql-term__definition">{word.definition}</span>
                <span className="ql-row">
                  {word.learned && (
                    <span className="ql-badge ql-badge--good">
                      <Check size={14} />
                      {t("Выучено")}
                    </span>
                  )}
                  <button
                    type="button"
                    className="ql-icon-button"
                    disabled={busy}
                    onClick={() => void run(() => speakCard(word.id))}
                    aria-label={t("Озвучить: {word}", { word: word.term })}
                  >
                    <Volume2 size={18} />
                  </button>
                </span>
              </li>
            ))}
          </ul>
        </>
      )}

      {dialog === "learn" && (
        <Dialog title={t("Заучивание")} onClose={() => setDialog(null)}>
          {LEARN_MODES.map((option) => (
            <ModeButton
              key={option.mode}
              option={option}
              disabled={starting}
              onClick={() => {
                setDialog(null);
                onStart(option.mode);
              }}
            />
          ))}
        </Dialog>
      )}
      {dialog === "add" && (
        <AddTermsDialog
          setId={setId}
          onClose={() => setDialog(null)}
          onAdded={() => {
            setDialog(null);
            void run(reload);
          }}
        />
      )}
      {dialog === "delete" && summary && (
        <ConfirmDialog
          title={t("Удалить набор")}
          message={t("Набор «{title}» удалится вместе с прогрессом.", { title: summary.title })}
          confirmLabel={t("Удалить")}
          busy={busy}
          onCancel={() => setDialog(null)}
          onConfirm={() =>
            void run(async () => {
              await deleteSet(setId);
              onBack();
            })
          }
        />
      )}
    </div>
  );
}
