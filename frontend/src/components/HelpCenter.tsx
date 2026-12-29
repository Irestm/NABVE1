import { CircleHelp, Clock, Cpu, Dumbbell, GraduationCap, Keyboard, Mic, Plug, Plus, ScrollText, Settings, Terminal, X } from "lucide-react";
import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { createPortal } from "react-dom";
import "./HelpCenter.css";
import { phrase, t } from "../i18n";
import type { Phrase } from "../i18n";

interface HelpSection {
  icon: ReactNode;
  title: Phrase;
  items: Phrase[];
}

const SECTIONS: HelpSection[] = [
  {
    icon: <Mic size={18} />,
    title: phrase("Голосом"),
    items: [
      phrase("Скажите «привет» — ассистент начнёт слушать. Или нажмите «Начать разговор» на главной."),
      phrase("Говорите обычным голосом. Когда вы замолчите, ассистент выполнит команду и ответит."),
      phrase("Скажите «стоп», чтобы прервать ответ. Стоп-слово меняется в «Настройки ассистента → Профиль»."),
      phrase("Если ассистент не уверен, он переспросит «Вы имели в виду…?» — ответьте «да» или «нет»."),
      phrase("Плохо понимает ваш голос? Пройдите «Настройки ассистента → Голос → Настройка под ваш голос»."),
    ],
  },
  {
    icon: <Keyboard size={18} />,
    title: phrase("Текстом"),
    items: [
      phrase("В «Текстовый ввод» работают те же команды и вопросы, что и голосом."),
      phrase("Там же видно, что ассистент отвечал голосом. Кнопка «Контекст» очищает память разговора."),
    ],
  },
  {
    icon: <Clock size={18} />,
    title: phrase("Несколько команд, таймеры и напоминания"),
    items: [
      phrase("Можно сказать несколько команд подряд: «открой стим и сделай погромче»."),
      phrase("Добавьте время, и команда выполнится позже: «выключи компьютер через час»."),
      phrase("Напоминания: «напомни завтра в 9 позвонить врачу». Важные напоминания ставят музыку на паузу и ждут ответа."),
    ],
  },
  {
    icon: <Terminal size={18} />,
    title: phrase("Системные команды"),
    items: [
      phrase("Громкость, яркость, сон, блокировка, профиль питания, проверка обновлений и установка программ — одной кнопкой."),
      phrase("Опасные действия (выключение, перезагрузка) ассистент сначала подтверждает."),
    ],
  },
  {
    icon: <Cpu size={18} />,
    title: phrase("Провайдеры ИИ"),
    items: [
      phrase("Ассистент идёт по цепочке провайдеров сверху вниз и переключается, если провайдер недоступен."),
      phrase("Вставьте API-ключ нужного провайдера или войдите в подписку Claude через Claude CLI."),
      phrase("Без ключей отвечает локальная модель (Ollama), если она установлена."),
    ],
  },
  {
    icon: <GraduationCap size={18} />,
    title: phrase("Обучение"),
    items: [
      phrase("Наборы карточек: вставьте список слов или соберите набор через Claude и учите его в разных режимах."),
      phrase("Слова с ошибками сами собираются в «Проблемные слова», а тренировка каждый день продолжает серию."),
    ],
  },
  {
    icon: <Plus size={18} />,
    title: phrase("Быстрый доступ"),
    items: [
      phrase("Нажмите «+» в меню слева, чтобы закрепить игру, команду или раздел. Плюс есть и на самих карточках и плитках."),
      phrase("Закреплённое можно перетаскивать, а крестик его убирает. Команды выполняются сразу, без перехода в раздел."),
    ],
  },
  {
    icon: <ScrollText size={18} />,
    title: phrase("Суфлёр"),
    items: [
      phrase("Вставьте текст или откройте файл и нажмите «Начать показ»: текст поплывёт с выбранной скоростью."),
      phrase("Пробел ставит на паузу, стрелки меняют скорость. Есть зеркало, метки, отсчёт и прозрачный фон."),
    ],
  },
  {
    icon: <Dumbbell size={18} />,
    title: phrase("Фитнес"),
    items: [
      phrase("Профиль, замеры, цели, дневник питания, прогресс-фото и чат с помощником — в разделе «Фитнес»."),
    ],
  },
  {
    icon: <Plug size={18} />,
    title: phrase("Интеграции"),
    items: [
      phrase("WordPress, Figma, Blender, YouTube, Spotify, GitHub, Telegram и офисный пакет. Нажмите на плитку, чтобы подключить."),
    ],
  },
  {
    icon: <Settings size={18} />,
    title: phrase("Настройки"),
    items: [
      phrase("«Дизайн» — вид ассистента и светлая или тёмная тема."),
      phrase("«Профиль», «Голос» и «Личность» — имя, голос и характер ассистента."),
      phrase("«Питание» — экономия батареи. «Диагностика» — отчёт, если что-то пошло не так."),
    ],
  },
];

const EXAMPLES: Phrase[] = [
  phrase("открой стим"),
  phrase("сделай погромче"),
  phrase("какая погода завтра"),
  phrase("напомни в 18:00 позвонить маме"),
  phrase("стоп"),
];

export function HelpCenter(): JSX.Element {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) {
      return undefined;
    }
    const onKeyDown = (event: KeyboardEvent): void => {
      if (event.key === "Escape") {
        setOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open]);

  return (
    <>
      <button
        type="button"
        className="help-center__trigger"
        onClick={() => setOpen(true)}
        aria-label={t("Как пользоваться")}
        title={t("Как пользоваться")}
      >
        <CircleHelp size={20} />
      </button>
      {open &&
        createPortal(
          <div className="help-center" role="dialog" aria-modal="true" aria-label={t("Как пользоваться")}>
            <div className="help-center__backdrop" onClick={() => setOpen(false)} />
            <div className="help-center__panel">
              <div className="help-center__header">
                <h2>{t("Как пользоваться")}</h2>
                <button
                  type="button"
                  className="help-center__close"
                  onClick={() => setOpen(false)}
                  aria-label={t("Закрыть")}
                >
                  <X size={18} />
                </button>
              </div>
              <div className="help-center__examples">
                <span className="help-center__examples-label">{t("Попробуйте сказать:")}</span>
                {EXAMPLES.map((example, index) => (
                  <span key={index} className="help-center__chip">
                    «{t(example)}»
                  </span>
                ))}
              </div>
              <div className="help-center__sections">
                {SECTIONS.map((section, index) => (
                  <section key={index} className="help-center__section">
                    <h3 className="help-center__section-title">
                      <span className="help-center__icon" aria-hidden="true">
                        {section.icon}
                      </span>
                      {t(section.title)}
                    </h3>
                    <ul className="help-center__list">
                      {section.items.map((item, itemIndex) => (
                        <li key={itemIndex}>{t(item)}</li>
                      ))}
                    </ul>
                  </section>
                ))}
              </div>
            </div>
          </div>,
          document.body,
        )}
    </>
  );
}
