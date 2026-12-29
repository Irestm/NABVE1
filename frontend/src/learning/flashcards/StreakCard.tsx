import type { NewDay, Streak } from "../../api/flashcards";
import { t } from "../../i18n";

const CYCLE = 10;

function StreakCells({ filled, status }: { filled: number; status: Streak["status"] }): JSX.Element {
  return (
    <div className={`ql-streak__cells ql-streak__cells--${status}`} aria-hidden="true">
      {Array.from({ length: CYCLE }, (_, index) => (
        <span key={index} className={index < filled ? "ql-streak__cell ql-streak__cell--on" : "ql-streak__cell"} />
      ))}
    </div>
  );
}

export function StreakCard({ streak }: { streak: Streak }): JSX.Element {
  return (
    <section className="ql-card ql-streak" aria-label={t("Серия дней")}>
      <div className="ql-streak__head">
        <span className="ql-streak__days">🔥 {t("Дней подряд: {count}", { count: streak.days })}</span>
        {streak.achievements.length > 0 && <span className="ql-streak__badges">{streak.achievements.join(" ")}</span>}
      </div>
      <StreakCells filled={streak.filled} status={streak.status} />
      <p className="ql-muted">{streak.note ?? t("Одна тренировка в день продолжает серию.")}</p>
    </section>
  );
}

export function NewDayCard({ day }: { day: NewDay }): JSX.Element {
  return (
    <section className="ql-card ql-streak" role="status">
      <span className="ql-streak__days">🔥 {t("Дней подряд: {count}", { count: day.days })}</span>
      <StreakCells filled={day.filled} status="active" />
      {day.after_reset && <p className="ql-muted">{day.after_reset}</p>}
      <p>{day.text}</p>
      {day.achievement_name && (
        <p className="ql-streak__achievement">
          {day.achievement_emoji} {t("Новое достижение: {name}", { name: day.achievement_name })}
        </p>
      )}
    </section>
  );
}
