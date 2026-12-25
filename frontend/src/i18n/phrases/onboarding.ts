import type { PhraseTable } from "../types";

export const onboardingPhrases = {
  "Как пользоваться": [
    "Як користуватися",
    "How to use",
  ],
  "Попробуйте сказать:": [
    "Спробуйте сказати:",
    "Try saying:",
  ],
  "открой стим": [
    "відкрий стім",
    "open steam",
  ],
  "сделай погромче": [
    "зроби гучніше",
    "turn it up",
  ],
  "какая погода завтра": [
    "яка погода завтра",
    "what's the weather tomorrow",
  ],
  "напомни в 18:00 позвонить маме": [
    "нагадай о 18:00 зателефонувати мамі",
    "remind me at 6 pm to call mom",
  ],
  "стоп": [
    "стоп",
    "stop",
  ],
  "Голосом": [
    "Голосом",
    "By voice",
  ],
  "Скажите «привет» — ассистент начнёт слушать. Или нажмите «Начать разговор» на главной.": [
    "Скажіть «привіт» — асистент почне слухати. Або натисніть «Почати розмову» на головній.",
    "Say “hello” and the assistant starts listening. Or press “Start conversation” on the home page.",
  ],
  "Говорите обычным голосом. Когда вы замолчите, ассистент выполнит команду и ответит.": [
    "Говоріть звичайним голосом. Коли ви замовкнете, асистент виконає команду й відповість.",
    "Speak normally. When you stop talking, the assistant runs the command and replies.",
  ],
  "Скажите «стоп», чтобы прервать ответ. Стоп-слово меняется в «Настройки ассистента → Профиль».": [
    "Скажіть «стоп», щоб перервати відповідь. Стоп-слово змінюється в «Налаштування асистента → Профіль».",
    "Say “stop” to interrupt a reply. The stop word can be changed in “Assistant settings → Profile”.",
  ],
  "Если ассистент не уверен, он переспросит «Вы имели в виду…?» — ответьте «да» или «нет».": [
    "Якщо асистент не впевнений, він перепитає «Ви мали на увазі…?» — відповідайте «так» або «ні».",
    "If the assistant is unsure, it asks “Did you mean…?” — answer “yes” or “no”.",
  ],
  "Плохо понимает ваш голос? Пройдите «Настройки ассистента → Голос → Настройка под ваш голос».": [
    "Погано розуміє ваш голос? Пройдіть «Налаштування асистента → Голос → Налаштування під ваш голос».",
    "Does it mishear you? Go through “Assistant settings → Voice → Tune to your voice”.",
  ],
  "Текстом": [
    "Текстом",
    "By text",
  ],
  "В «Текстовый ввод» работают те же команды и вопросы, что и голосом.": [
    "У «Текстовому введенні» працюють ті самі команди й запитання, що й голосом.",
    "“Text input” accepts the same commands and questions as voice.",
  ],
  "Там же видно, что ассистент отвечал голосом. Кнопка «Контекст» очищает память разговора.": [
    "Там же видно, що асистент відповідав голосом. Кнопка «Контекст» очищає пам'ять розмови.",
    "It also shows what the assistant said by voice. The “Context” button clears the conversation memory.",
  ],
  "Несколько команд, таймеры и напоминания": [
    "Кілька команд, таймери й нагадування",
    "Several commands, timers and reminders",
  ],
  "Можно сказать несколько команд подряд: «открой стим и сделай погромче».": [
    "Можна сказати кілька команд поспіль: «відкрий стім і зроби гучніше».",
    "You can say several commands in a row: “open steam and turn it up”.",
  ],
  "Добавьте время, и команда выполнится позже: «выключи компьютер через час».": [
    "Додайте час, і команда виконається пізніше: «вимкни комп'ютер через годину».",
    "Add a time and the command runs later: “shut down the computer in an hour”.",
  ],
  "Напоминания: «напомни завтра в 9 позвонить врачу». Важные напоминания ставят музыку на паузу и ждут ответа.": [
    "Нагадування: «нагадай завтра о 9 зателефонувати лікарю». Важливі нагадування ставлять музику на паузу й чекають відповіді.",
    "Reminders: “remind me tomorrow at 9 to call the doctor”. Important reminders pause music and wait for your reply.",
  ],
  "Громкость, яркость, сон, блокировка, профиль питания, проверка обновлений и установка программ — одной кнопкой.": [
    "Гучність, яскравість, сон, блокування, профіль живлення, перевірка оновлень і встановлення програм — однією кнопкою.",
    "Volume, brightness, sleep, lock, power profile, update checks and installing apps — in one click.",
  ],
  "Опасные действия (выключение, перезагрузка) ассистент сначала подтверждает.": [
    "Небезпечні дії (вимкнення, перезавантаження) асистент спершу підтверджує.",
    "Risky actions (shutdown, restart) are confirmed first.",
  ],
  "Ассистент идёт по цепочке провайдеров сверху вниз и переключается, если провайдер недоступен.": [
    "Асистент іде ланцюжком провайдерів згори донизу й перемикається, якщо провайдер недоступний.",
    "The assistant goes down the provider chain and switches if a provider is unavailable.",
  ],
  "Вставьте API-ключ нужного провайдера или войдите в подписку Claude через Claude CLI.": [
    "Вставте API-ключ потрібного провайдера або увійдіть у підписку Claude через Claude CLI.",
    "Paste a provider's API key or sign in to your Claude subscription via the Claude CLI.",
  ],
  "Без ключей отвечает локальная модель (Ollama), если она установлена.": [
    "Без ключів відповідає локальна модель (Ollama), якщо її встановлено.",
    "Without keys, the local model (Ollama) answers if it is installed.",
  ],
  "Английский по сериалам и фильмам: вставьте ссылку или файл .srt — NABVE выберет слова и выражения и соберёт квиз.": [
    "Англійська за серіалами й фільмами: вставте посилання або файл .srt — NABVE вибере слова й вирази та збере квіз.",
    "English from shows and films: paste a link or an .srt file and NABVE picks words and phrases and builds a quiz.",
  ],
  "Боковой ассистент объясняет слова и фразы прямо во время урока.": [
    "Бічний асистент пояснює слова й фрази просто під час уроку.",
    "The side assistant explains words and phrases right during the lesson.",
  ],
  "Профиль, замеры, цели, дневник питания, прогресс-фото и чат с помощником — в разделе «Фитнес».": [
    "Профіль, заміри, цілі, щоденник харчування, прогрес-фото й чат із помічником — у розділі «Фітнес».",
    "Profile, measurements, goals, meal diary, progress photos and a helper chat — in “Fitness”.",
  ],
  "WordPress, Figma, Blender, YouTube, Spotify, GitHub, Telegram и офисный пакет. Нажмите на плитку, чтобы подключить.": [
    "WordPress, Figma, Blender, YouTube, Spotify, GitHub, Telegram та офісний пакет. Натисніть на плитку, щоб підключити.",
    "WordPress, Figma, Blender, YouTube, Spotify, GitHub, Telegram and the office suite. Click a tile to connect.",
  ],
  "«Дизайн» — вид ассистента и светлая или тёмная тема.": [
    "«Дизайн» — вигляд асистента та світла чи темна тема.",
    "“Design” — the assistant's look and the light or dark theme.",
  ],
  "«Профиль», «Голос» и «Личность» — имя, голос и характер ассистента.": [
    "«Профіль», «Голос» і «Особистість» — ім'я, голос і характер асистента.",
    "“Profile”, “Voice” and “Personality” — the assistant's name, voice and character.",
  ],
  "«Питание» — экономия батареи. «Диагностика» — отчёт, если что-то пошло не так.": [
    "«Живлення» — економія батареї. «Діагностика» — звіт, якщо щось пішло не так.",
    "“Power” — battery saving. “Diagnostics” — a report if something goes wrong.",
  ],
} satisfies PhraseTable;
