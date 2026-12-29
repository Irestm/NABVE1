import { useCallback, useEffect, useState } from "react";
import { CheckCheck, Plus, Trash2, Volume2 } from "lucide-react";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import { PROBLEM_SET_ID, deleteSet, getSet, setVoiceLanguage } from "../../api/flashcards";
import type { GameMode, SetDetails } from "../../api/flashcards";
import { phrase, t } from "../../i18n";
import type { Phrase } from "../../i18n";
import { Avatar } from "./Avatar";
import { ChatHeader } from "./ChatHeader";
import { Dialog } from "./Dialog";
import { ProgressBar } from "./ProgressBar";
import { AddTermsDialog } from "./SetDialogs";
import { VoiceLanguageSelect } from "./VoiceLanguageSelect";
import { speakCard } from "./audio";
import { useTask } from "../../hooks/useTask";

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
  icon: string;
  title: Phrase;
  hint: Phrase;
}

const MODES: ModeOption[] = [
  { mode: "cards", icon: "🃏", title: phrase("Карточки"), hint: phrase("Листать и переворачивать") },
  { mode: "test", icon: "📝", title: phrase("Тест"), hint: phrase("До 20 вопросов, не больше 4 ошибок") },
  { mode: "match", icon: "🧩", title: phrase("Подбор"), hint: phrase("6 пар на время") },
  { mode: "study", icon: "📖", title: phrase("Углублённое изучение"), hint: phrase("Заучивание, подбор и письмо") },
];

const LEARN_MODES: ModeOption[] = [
  {
    mode: "deep",
    icon: "🎯",
    title: phrase("Выучить досконально"),
    hint: phrase("По 10 слов: сначала выбор из вариантов, потом письменно. Ошибки возвращаются в конец."),
  },
  { mode: "review", icon: "🔁", title: phrase("Повторить с вариантами"), hint: phrase("Только слова, которые вы уже проходили.") },
  { mode: "reviewin", icon: "✍️", title: phrase("Повторить письменно"), hint: phrase("Те же слова, но ответ нужно написать.") },
];

type OpenDialog = "learn" | "add" | "delete" | null;

function ModeLabel({ icon, title, hint }: { icon: string; title: string; hint: string }): JSX.Element {
  return (
    <>
      <span className="ql-mode__icon" aria-hidden="true">
        {icon}
      </span>
      <span className="ql-mode__text">
        <span className="ql-mode__title">{title}</span>
        <span className="ql-mode__hint">{hint}</span>
      </span>
    </>
  );
}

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
      <ModeLabel icon={option.icon} title={t(option.title)} hint={t(option.hint)} />
    </button>
  );
}

export function SetScreen({ setId, languages, starting, onBack, onStart, onResume }: SetScreenProps): JSX.Element {
  const [details, setDetails] = useState<SetDetails | null>(null);
  const [dialog, setDialog] = useState<OpenDialog>(null);
  const { busy, error, run } = useTask();
  const speech = useTask();
  const isProblemSet = setId === PROBLEM_SET_ID;

  const reload = useCallback(async (): Promise<void> => setDetails(await getSet(setId)), [setId]);

  useEffect(() => {
    void run(reload);
  }, [reload, run]);

  const summary = details?.summary;
  const words = details?.words ?? [];
  const locked = starting || words.length === 0;

  return (
    <div className="ql-window">
      <ChatHeader
        title={summary?.title ?? ""}
        subtitle={details ? t("Слов: {count}", { count: words.length }) : t("Загрузка…")}
        avatar={
          isProblemSet ? (
            <Avatar seed={1} title="" symbol="❗" />
          ) : (
            <Avatar seed={setId} title={summary?.title ?? ""} percent={summary?.percent ?? 0} />
          )
        }
        backLabel={t("Все наборы")}
        onBack={onBack}
      >
        {summary && !isProblemSet && (
          <>
            <button type="button" className="ql-button" onClick={() => setDialog("add")}>
              <Plus size={18} />
              {t("Добавить слова")}
            </button>
            <button
              type="button"
              className="ql-icon-button"
              onClick={() => setDialog("delete")}
              aria-label={t("Удалить набор")}
            >
              <Trash2 size={20} />
            </button>
          </>
        )}
      </ChatHeader>

      <div className="ql-chat">
        {(error || speech.error) && (
          <p className="ql-service ql-service--bad" role="alert">
            {error || speech.error}
          </p>
        )}

        {summary && details && (
          <div className="ql-message">
            <div className="ql-bubble">
              {isProblemSet ? (
                <>
                  {words.length === 0 && <strong>{t("Проблемных слов нет")}</strong>}
                  <p>{t("Сюда сами попадают слова с ошибками из всех наборов. Выученное слово исчезает отсюда.")}</p>
                </>
              ) : (
                <>
                  <strong>{t("Пройдено: {percent}%", { percent: summary.percent })}</strong>
                  <ProgressBar percent={summary.percent} label={t("Прогресс набора")} />
                  <p className="ql-muted">
                    {t("Заучивание {learn}% · Тест {test}% · Подбор {match}%", { ...details.parts })}
                  </p>
                  {words.length === 0 && <p>{t("В наборе пока нет слов")}</p>}
                </>
              )}
            </div>
            {summary.paused_percent !== null && (
              <button type="button" className="ql-key ql-key--accent" disabled={starting} onClick={onResume}>
                {t("Продолжить заучивание: {percent}%", { percent: summary.paused_percent })}
              </button>
            )}
            {words.length > 0 && (
              <div className="ql-keyboard">
                <button type="button" className="ql-mode" disabled={locked} onClick={() => setDialog("learn")}>
                  <ModeLabel icon="🧠" title={t("Заучивание")} hint={t("Выбор из вариантов и письменно")} />
                </button>
                {MODES.map((option) => (
                  <ModeButton key={option.mode} option={option} disabled={locked} onClick={() => onStart(option.mode)} />
                ))}
              </div>
            )}
          </div>
        )}

        {words.length > 0 && (
          <div className="ql-message">
            <div className="ql-bubble">
              <div className="ql-bubble__head">
                <h3 className="ql-section-title">{t("Слова")}</h3>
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
                    <span>{word.definition}</span>
                    {word.learned ? (
                      <span className="ql-term__learned" role="img" aria-label={t("Выучено")} title={t("Выучено")}>
                        <CheckCheck size={18} />
                      </span>
                    ) : (
                      <span />
                    )}
                    <button
                      type="button"
                      className="ql-icon-button"
                      disabled={speech.busy}
                      onClick={() => void speech.run(() => speakCard(word.id))}
                      aria-label={t("Озвучить: {word}", { word: word.term })}
                    >
                      <Volume2 size={18} />
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </div>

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
          onChanged={() => void run(reload)}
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
