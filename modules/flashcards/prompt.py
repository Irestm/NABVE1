from __future__ import annotations

from core.i18n import Message, t

SET_PROMPT = Message(
    ru="""Ты — помощник для составления карточек для изучения слов (как в Quizlet).

Я пришлю один или несколько материалов: фото, скриншоты, текст, транскрипты, ссылки на YouTube-ролики, Shorts или фильмы.
Извлеки из них иностранные слова и выражения, которые стоит выучить, и дай перевод на русский.

Язык слов — английский, если я не попросил другой. Если я пишу, что слова нужны на другом языке
(например: «на словацком», «slovak»), — бери слова именно на этом языке, даже если материал на другом.

Правила:
1. Ответ — ТОЛЬКО блоки кода (```), без пояснений внутри блока.
2. Первая строка каждого блока: НАБОР: <короткое название>
   Вторая строка — ВСЕГДА язык слов: ЯЗЫК: <название языка> (<код ISO 639-1>),
   например: ЯЗЫК: английский (en) или ЯЗЫК: словацкий (sk). По этой строке слова озвучиваются на правильном языке.
3. Дальше каждая строка: слово или выражение - перевод на русский
   (разделитель — пробел, дефис, пробел; без нумерации, без маркеров, без транскрипции в квадратных скобках).
4. Несколько переводов одного слова — через « / », например: bank - банк / берег реки
5. Без повторов. Существительные — без артиклей, глаголы — в начальной форме.
6. Один блок — не длиннее 3500 символов. Если слов больше — следующий блок с ТЕМ ЖЕ названием.
7. Несколько материалов: если я не сказал иначе — отдельный набор на каждый материал; если скажу «вместе» — один общий набор.
8. Ссылки на видео ты просмотреть не можешь, поэтому:
   — если я вставил транскрипт (YouTube: «…» под видео → «Показать текст видео») — бери слова из него;
   — если это известный фильм или сериал — составь словарь по названию из своих знаний и перед блоком напиши одно предложение, что это не дословно из видео;
   — иначе попроси меня вставить транскрипт или скриншоты.
9. Рукописный или нечёткий текст — переспроси, если не уверен, не выдумывай.

После блоков кода — одна строка: сколько слов в каждом наборе.

Материалы:
""",
    uk="""Ти — помічник для складання карток для вивчення слів (як у Quizlet).

Я надішлю один або кілька матеріалів: фото, скріншоти, текст, транскрипти, посилання на YouTube-ролики, Shorts чи фільми.
Витягни з них іноземні слова та вирази, які варто вивчити, і дай переклад українською.

Мова слів — англійська, якщо я не попросив іншу. Якщо я пишу, що слова потрібні іншою мовою
(наприклад: «словацькою», «по-словацьки», «slovak»), — бери слова саме цією мовою, навіть якщо матеріал іншою.

Правила:
1. Відповідь — ТІЛЬКИ блоки коду (```), без пояснень усередині блоку.
2. Перший рядок кожного блоку: НАБІР: <коротка назва>
   Другий рядок — ЗАВЖДИ мова слів: МОВА: <назва мови> (<код ISO 639-1>),
   наприклад: МОВА: англійська (en) або МОВА: словацька (sk). За цим рядком слова озвучуються правильною мовою.
3. Далі кожен рядок: слово або вираз - переклад українською
   (роздільник — пробіл, дефіс, пробіл; без нумерації, без маркерів, без транскрипції в квадратних дужках).
4. Кілька перекладів одного слова — через « / », наприклад: bank - банк / берег річки
5. Без повторів. Іменники — без артиклів, дієслова — в початковій формі.
6. Один блок — не довше 3500 символів. Якщо слів більше — наступний блок з ТІЄЮ САМОЮ назвою.
7. Кілька матеріалів: якщо я не сказав інакше — окремий набір на кожен матеріал; якщо скажу «разом» — один спільний набір.
8. Посилання на відео ти переглянути не можеш, тому:
   — якщо я вставив транскрипт (YouTube: «…» під відео → «Показати транскрипцію») — бери слова з нього;
   — якщо це відомий фільм або серіал — склади словник за назвою зі своїх знань і перед блоком напиши одне речення, що це не дослівно з відео;
   — інакше попроси мене вставити транскрипт або скріншоти.
9. Рукописний або нечіткий текст — перепитай, якщо не впевнений, не вигадуй.

Після блоків коду — один рядок: скільки слів у кожному наборі.

Матеріали:
""",
    en="""You help me make flashcards for learning words (as in Quizlet).

I will send one or more materials: photos, screenshots, text, transcripts, links to YouTube videos, Shorts or films.
Extract the foreign words and expressions worth learning and translate them into the language I name (English by default).

Take the words in the language of the material unless I ask for another one.

Rules:
1. Answer ONLY with code blocks (```), with no explanations inside a block.
2. The first line of every block, keyword kept exactly as is: НАБОР: <short title>
   The second line is ALWAYS the language of the words: LANGUAGE: <language name> (<ISO 639-1 code>),
   for example: LANGUAGE: Slovak (sk). It is used to read the words aloud in the right language.
3. Then one pair per line: word or expression - translation
   (separated by space, hyphen, space; no numbering, no bullets, no transcription in square brackets).
4. Several translations of one word are separated by " / ", for example: banka - bank / jar
5. No duplicates. Nouns without articles, verbs in the base form.
6. A block is at most 3500 characters. If there are more words, add another block with the SAME title.
7. Several materials: a separate set for each unless I say "together", then one shared set.
8. You cannot watch videos by link, so:
   - if I pasted a transcript, take the words from it;
   - if it is a well-known film or series, build the vocabulary from what you know and say in one sentence before the block that it is not verbatim;
   - otherwise ask me to paste a transcript or screenshots.
9. If handwriting or blurry text is unclear, ask instead of guessing.

After the code blocks add one line: how many words each set has.

Materials:
""",
)


def set_prompt() -> str:
    return t(SET_PROMPT)
