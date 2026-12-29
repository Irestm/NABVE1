import { useState } from "react";
import { Combine, Import, Plus, TriangleAlert } from "lucide-react";
import { PROBLEM_SET_ID } from "../../api/flashcards";
import type { Game, Overview, SetSummary } from "../../api/flashcards";
import { t } from "../../i18n";
import { ProgressBar } from "./ProgressBar";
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

type OpenDialog = "create" | "import" | "merge" | null;

function SetCard({ item, onOpen }: { item: SetSummary; onOpen: () => void }): JSX.Element {
  return (
    <li>
      <button type="button" className="ql-card ql-set" onClick={onOpen}>
        <span className="ql-set__title">{item.title}</span>
        <span className="ql-muted">{t("Слов: {count}", { count: item.total })}</span>
        <span className="ql-set__footer">
          {item.paused_percent !== null && (
            <span className="ql-badge ql-badge--warn">{t("На паузе: {percent}%", { percent: item.paused_percent })}</span>
          )}
          <span className={item.percent === 100 ? "ql-badge ql-badge--good" : "ql-badge"}>
            {t("Пройдено: {percent}%", { percent: item.percent })}
          </span>
        </span>
        <ProgressBar percent={item.percent} label={t("Прогресс набора")} />
      </button>
    </li>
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
    <div className="ql-screen">
      <div className="ql-row ql-row--spread">
        <h2 className="ql-page-title">{t("Наборы карточек")}</h2>
        <div className="ql-row">
          <button type="button" className="ql-button ql-button--primary" onClick={() => setDialog("create")}>
            <Plus size={18} />
            {t("Новый набор")}
          </button>
          <button type="button" className="ql-button ql-button--ghost" onClick={() => setDialog("import")}>
            <Import size={18} />
            {t("Импорт из Claude")}
          </button>
          {sets.length > 1 && (
            <button type="button" className="ql-button ql-button--ghost" onClick={() => setDialog("merge")}>
              <Combine size={18} />
              {t("Объединить")}
            </button>
          )}
        </div>
      </div>

      {activeGame && (
        <section className="ql-card ql-row ql-row--spread">
          <span>{t("Незаконченная тренировка: {title}", { title: activeGame.title })}</span>
          <button type="button" className="ql-button ql-button--primary" onClick={onContinue}>
            {t("Продолжить")}
          </button>
        </section>
      )}

      <StreakCard streak={overview.streak} />

      {sets.length === 0 ? (
        <section className="ql-card ql-empty">
          <p className="ql-empty__title">{t("Наборов пока нет")}</p>
          <p className="ql-muted">{t("Вставьте список слов сами или попросите Claude собрать набор по вашему материалу.")}</p>
        </section>
      ) : (
        <>
          <div className="ql-row">
            <button type="button" className="ql-button ql-button--ghost" onClick={() => onOpenSet(PROBLEM_SET_ID)}>
              <TriangleAlert size={18} />
              {t("Проблемные слова: {count}", { count: problemCount })}
            </button>
            <button
              type="button"
              className="ql-button ql-button--ghost"
              disabled={wordCount < 2}
              onClick={onStartGeneral}
            >
              {t("Проверить все слова")}
            </button>
          </div>
          <ul className="ql-set-grid">
            {sets.map((item) => (
              <SetCard key={item.id} item={item} onOpen={() => onOpenSet(item.id)} />
            ))}
          </ul>
        </>
      )}

      {dialog === "create" && (
        <CreateSetDialog languages={overview.voice_languages} onClose={close} onCreated={onOpenSet} />
      )}
      {dialog === "import" && (
        <ImportDialog
          onClose={close}
          onImported={() => {
            close();
            onChanged();
          }}
        />
      )}
      {dialog === "merge" && <MergeDialog sets={sets} onClose={close} onMerged={onOpenSet} />}
    </div>
  );
}
