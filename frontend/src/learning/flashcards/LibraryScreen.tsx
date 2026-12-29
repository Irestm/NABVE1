import { useState } from "react";
import type { ReactNode } from "react";
import { Combine, Import, Plus } from "lucide-react";
import { PROBLEM_SET_ID } from "../../api/flashcards";
import type { Game, Overview, SetSummary } from "../../api/flashcards";
import type { StoredPin } from "../../api/quickPanel";
import { t } from "../../i18n";
import { PinButton } from "../../quickPanel/PinButton";
import { GENERAL_TRAINING, PROBLEM_WORDS, toPin } from "../../quickPanel/catalog";
import { Avatar } from "./Avatar";
import { CreateSetDialog, ImportDialog, MergeDialog } from "./SetDialogs";
import { StreakCard } from "./StreakCard";

interface LibraryScreenProps {
  overview: Overview;
  activeGame: Game | null;
  onOpenSet: (setId: number) => void;
  onContinue: () => void;
  onStartGeneral: () => void;
  onChanged: () => void;
}

const PROBLEM_SEED = 1;
const GENERAL_SEED = 5;

type OpenDialog = "create" | "import" | "merge" | null;

interface ChatRowProps {
  avatar: ReactNode;
  title: string;
  subtitle: string;
  badge?: ReactNode;
  disabled?: boolean;
  pin?: StoredPin;
  onOpen: () => void;
}

function ChatRow({ avatar, title, subtitle, badge, disabled, pin, onOpen }: ChatRowProps): JSX.Element {
  return (
    <li className="ql-chat-item">
      <button type="button" className="ql-chat-row" disabled={disabled} onClick={onOpen}>
        {avatar}
        <span className="ql-chat-row__text">
          <span className="ql-chat-row__title">{title}</span>
          <span className="ql-muted">{subtitle}</span>
        </span>
        {badge}
      </button>
      {pin && <PinButton pin={pin} title={title} />}
    </li>
  );
}

function SetRow({ item, onOpen }: { item: SetSummary; onOpen: () => void }): JSX.Element {
  const words = t("Слов: {count}", { count: item.total });
  const paused = item.paused_percent === null ? "" : ` · ${t("На паузе: {percent}%", { percent: item.paused_percent })}`;
  return (
    <ChatRow
      avatar={<Avatar seed={item.id} title={item.title} percent={item.percent} />}
      title={item.title}
      subtitle={`${words}${paused}`}
      badge={
        <span className={item.percent === 100 ? "ql-badge ql-badge--good" : "ql-badge"}>
          {t("Пройдено: {percent}%", { percent: item.percent })}
        </span>
      }
      pin={{ id: `set:${item.id}`, title: item.title, icon: null }}
      onOpen={onOpen}
    />
  );
}

export function LibraryScreen({
  overview,
  activeGame,
  onOpenSet,
  onContinue,
  onStartGeneral,
  onChanged,
}: LibraryScreenProps): JSX.Element {
  const [dialog, setDialog] = useState<OpenDialog>(null);
  const { sets, problem_count: problemCount } = overview;
  const wordCount = sets.reduce((sum, item) => sum + item.total, 0);

  function close(): void {
    setDialog(null);
  }

  return (
    <div className="ql-window">
      <header className="ql-header">
        <div className="ql-header__text">
          <h2 className="ql-header__title">{t("Наборы карточек")}</h2>
        </div>
        <div className="ql-header__actions">
          <button type="button" className="ql-button ql-button--primary" onClick={() => setDialog("create")}>
            <Plus size={18} />
            {t("Новый набор")}
          </button>
          <button type="button" className="ql-button" onClick={() => setDialog("import")}>
            <Import size={18} />
            {t("Импорт из Claude")}
          </button>
          {sets.length > 1 && (
            <button type="button" className="ql-button" onClick={() => setDialog("merge")}>
              <Combine size={18} />
              {t("Объединить")}
            </button>
          )}
        </div>
      </header>

      {activeGame && (
        <section className="ql-pinned">
          <span>{t("Незаконченная тренировка: {title}", { title: activeGame.title })}</span>
          <button type="button" className="ql-button ql-button--primary ql-button--small" onClick={onContinue}>
            {t("Продолжить")}
          </button>
        </section>
      )}

      <StreakCard streak={overview.streak} />

      {sets.length === 0 ? (
        <section className="ql-empty">
          <p className="ql-sticker" aria-hidden="true">
            📚
          </p>
          <p className="ql-empty__title">{t("Наборов пока нет")}</p>
          <p className="ql-muted">{t("Вставьте список слов сами или попросите Claude собрать набор по вашему материалу.")}</p>
        </section>
      ) : (
        <ul className="ql-chat-list">
          <ChatRow
            avatar={<Avatar seed={PROBLEM_SEED} title="" symbol="❗" />}
            title={t("Проблемные слова")}
            subtitle={t("Слова с ошибками из всех наборов")}
            badge={problemCount > 0 && <span className="ql-badge ql-badge--count">{problemCount}</span>}
            pin={toPin(PROBLEM_WORDS)}
            onOpen={() => onOpenSet(PROBLEM_SET_ID)}
          />
          <ChatRow
            avatar={<Avatar seed={GENERAL_SEED} title="" symbol="🎯" />}
            title={t("Проверить все слова")}
            subtitle={t("Слов: {count}", { count: wordCount })}
            disabled={wordCount < 2}
            pin={toPin(GENERAL_TRAINING)}
            onOpen={onStartGeneral}
          />
          {sets.map((item) => (
            <SetRow key={item.id} item={item} onOpen={() => onOpenSet(item.id)} />
          ))}
        </ul>
      )}

      {dialog === "create" && (
        <CreateSetDialog languages={overview.voice_languages} onClose={close} onCreated={onOpenSet} onChanged={onChanged} />
      )}
      {dialog === "import" && (
        <ImportDialog
          onClose={close}
          onChanged={onChanged}
          onImported={() => {
            close();
            onChanged();
          }}
        />
      )}
      {dialog === "merge" && <MergeDialog sets={sets} onClose={close} onMerged={onOpenSet} onChanged={onChanged} />}
    </div>
  );
}
