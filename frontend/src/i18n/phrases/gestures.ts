import type { PhraseTable } from "../types";

export const gesturesPhrases = {
  "Камера": [
    "Камера",
    "Camera",
  ],
  "Нужна веб-камера, не занятая другим приложением (Zoom, OBS, браузер). На Linux — сессия X11.": [
    "Потрібна веб-камера, не зайнята іншою програмою (Zoom, OBS, браузер). На Linux — сесія X11.",
    "You need a webcam that no other app is using (Zoom, OBS, a browser). On Linux, an X11 session.",
  ],
  "Курсор — указательный палец": [
    "Курсор — вказівний палець",
    "Cursor: index finger",
  ],
  "Поднесите руку к камере, вытянув ОДИН указательный палец (средний при этом поджат). Обычный курсор ОС увеличится в 1,5 раза (один курсор — без второго поверх) и будет становиться в ту точку экрана, куда смотрит кончик указательного — прямое абсолютное наведение, без разгона и инерции. Указали на угол кадра — курсор в углу экрана. Кадр зеркалится (палец вправо — курсор вправо). Курсор движется, пока вытянут только указательный; сжали кулак, опустили руку, убрали указательный ИЛИ подняли рядом средний (это скролл, см. ниже) — курсор замирает. Клатч: убрали позу, переставили руку, снова вытянули указательный — продолжаете с новой точки.": [
    "Піднесіть руку до камери, витягнувши ОДИН вказівний палець (середній при цьому зігнутий). Звичайний курсор ОС збільшиться в 1,5 раза (один курсор — без другого поверх) і ставатиме в ту точку екрана, куди дивиться кінчик вказівного — пряме абсолютне наведення, без розгону та інерції. Вказали на кут кадру — курсор у куті екрана. Кадр віддзеркалюється (палець праворуч — курсор праворуч). Курсор рухається, поки витягнутий лише вказівний; стиснули кулак, опустили руку, прибрали вказівний АБО підняли поруч середній (це скрол, див. нижче) — курсор завмирає. Клатч: прибрали позу, переставили руку, знову витягнули вказівний — продовжуєте з нової точки.",
    "Bring your hand to the camera with ONLY the index finger extended (the middle one bent). The normal system cursor becomes 1.5 times larger (one cursor, no second one on top) and goes to the point on the screen where your fingertip points: direct absolute pointing, with no acceleration or inertia. Point at a corner of the frame and the cursor is in the corner of the screen. The frame is mirrored (finger to the right, cursor to the right). The cursor moves while only the index finger is extended; make a fist, lower your hand, fold the index finger OR raise the middle one next to it (that is scrolling, see below) and it stops. Clutch: drop the pose, move your hand, extend the index finger again and continue from the new point.",
  ],
  "Скролл страницы — два пальца": [
    "Скрол сторінки — два пальці",
    "Page scroll: two fingers",
  ],
  "Вытяните указательный и средний вместе (знак «V» / «peace»). Курсор замирает, и вертикальное движение кисти крутит колесо мыши: ведёте руку вверх — страница листается вверх, вниз — вниз. Скорость привязана к тому, насколько сместился кончик; мелкое дрожание игнорируется. Опустили средний обратно — вернулись в режим курсора. Направление можно инвертировать переменной окружения NABVE_GESTURE_SCROLL_INVERT.": [
    "Витягніть вказівний і середній разом (знак «V» / «peace»). Курсор завмирає, і вертикальний рух кисті крутить колесо миші: ведете руку вгору — сторінка гортається вгору, вниз — униз. Швидкість залежить від того, наскільки змістився кінчик; дрібне тремтіння ігнорується. Опустили середній назад — повернулися в режим курсора. Напрямок можна інвертувати змінною середовища NABVE_GESTURE_SCROLL_INVERT.",
    "Extend the index and middle fingers together (the “V” or “peace” sign). The cursor stops and moving your hand vertically turns the mouse wheel: hand up scrolls the page up, hand down scrolls it down. The speed depends on how far the fingertip has moved; small trembling is ignored. Lower the middle finger to return to cursor mode. You can invert the direction with the NABVE_GESTURE_SCROLL_INVERT environment variable.",
  ],
  "Левый клик и перетаскивание": [
    "Лівий клік і перетягування",
    "Left click and drag",
  ],
  "Сожмите руку в кулак — все четыре пальца (указательный, средний, безымянный, мизинец), большой палец прижмите к ним, а не оттопыривайте. Это левый клик ровно там, где стоял курсор: пока вы начинаете сжимать кулак, указательный опускается и курсор сам замирает, так что нажатие всегда попадает в цель. MediaPipe уверенно держит кулак в кадре — в отличие от сведения двух кончиков, которое терялось. Держите кулак и ведите рукой — перетаскивание (курсор снова следует за кистью). Разжали — отпускание. Быстрый повтор после явного разжатия — двойной клик; «дребезжащий» у порога жест не строчит кликами. Порог сжатия подстраивается фазой калибровки CLICK под вашу руку.": [
    "Стисніть руку в кулак — усі чотири пальці (вказівний, середній, безіменний, мізинець), великий палець притисніть до них, а не відстовбурчуйте. Це лівий клік рівно там, де стояв курсор: поки ви починаєте стискати кулак, вказівний опускається і курсор сам завмирає, тож натискання завжди потрапляє в ціль. MediaPipe впевнено тримає кулак у кадрі — на відміну від зведення двох кінчиків, яке губилося. Тримайте кулак і ведіть рукою — перетягування (курсор знову йде за кистю). Розтиснули — відпускання. Швидкий повтор після явного розтискання — подвійний клік; жест, що «деренчить» біля порога, не строчить кліками. Поріг стискання підлаштовується фазою калібрування CLICK під вашу руку.",
    "Make a fist with all four fingers (index, middle, ring, little) and press the thumb against them instead of sticking it out. This is a left click exactly where the cursor was: as you start to close your fist, the index finger drops and the cursor stops by itself, so the click always hits the target. MediaPipe tracks a fist reliably, unlike bringing two fingertips together, which used to get lost. Hold the fist and move your hand to drag (the cursor follows your hand again). Open it to release. A quick repeat after clearly opening the hand is a double click; a gesture that “rattles” near the threshold does not fire a burst of clicks. The CLICK calibration phase adjusts the threshold to your hand.",
  ],
  "Правый клик": [
    "Правий клік",
    "Right click",
  ],
  "Сожмите кулак и оттопырьте большой палец вверх (жест «класс» / 👍) — так, чтобы большой палец торчал в сторону от сжатых пальцев, а не лежал поверх них. Одиночный правый клик; чтобы повторить — разожмите и снова покажите 👍. Обычный кулак (большой палец прижат) правый клик не вызывает.": [
    "Стисніть кулак і відстовбурчте великий палець угору (жест «клас» / 👍) — так, щоб великий палець стирчав убік від стиснутих пальців, а не лежав поверх них. Одиночний правий клік; щоб повторити — розтисніть і знову покажіть 👍. Звичайний кулак (великий палець притиснутий) правого кліку не викликає.",
    "Make a fist and stick your thumb up (the “thumbs up” 👍 gesture), so that the thumb points away from the closed fingers instead of lying on them. It is a single right click; to repeat, open your hand and show 👍 again. An ordinary fist (thumb pressed in) does not cause a right click.",
  ],
  "Раскрытая ладонь — «ничего не делаю»": [
    "Розкрита долоня — «нічого не роблю»",
    "Open palm: “doing nothing”",
  ],
  "Раскройте ладонь: указательный вытянут, а большой палец отведён в сторону от остальных. В этой позе система вас по-прежнему видит и всё распознаёт, но курсор стоит на месте, а клик и скролл не срабатывают. Это нужно, чтобы после наведения/клика спокойно перенести руку в удобное место и не задеть ничего по дороге. Убрали большой палец обратно к ладони — снова обычное управление.": [
    "Розкрийте долоню: вказівний витягнутий, а великий палець відведений убік від решти. У цій позі система вас, як і раніше, бачить і все розпізнає, але курсор стоїть на місці, а клік і скрол не спрацьовують. Це потрібно, щоб після наведення чи кліку спокійно перенести руку в зручне місце й нічого не зачепити дорогою. Прибрали великий палець назад до долоні — знову звичайне керування.",
    "Open your palm: the index finger extended and the thumb moved away from the others. In this pose the system still sees you and recognizes everything, but the cursor stays put and clicks and scrolling do not fire. Use it after pointing or clicking to move your hand to a comfortable place without touching anything on the way. Bring the thumb back to the palm for normal control.",
  ],
  "Если камера потеряла руку": [
    "Якщо камера загубила руку",
    "If the camera loses your hand",
  ],
  "Когда камера надолго теряет руку (ушла из кадра, резкий разворот, свет мигнул), курсор начинает пульсировать — то увеличивается, то уменьшается — и голос один раз говорит об этом. Просто поднимите раскрытую ладонь к камере: трекинг подхватится заново, и можно продолжать. Пульс срабатывает при каждой потере, голос — не чаще раза в 10 минут, чтобы не надоедать.": [
    "Коли камера надовго губить руку (вийшла з кадру, різкий розворот, світло блимнуло), курсор починає пульсувати — то збільшується, то зменшується — і голос один раз говорить про це. Просто підніміть розкриту долоню до камери: трекінг підхопиться знову, і можна продовжувати. Пульс спрацьовує за кожної втрати, голос — не частіше ніж раз на 10 хвилин, щоб не набридати.",
    "When the camera loses your hand for a while (it left the frame, turned sharply, the light flickered), the cursor starts to pulse, growing and shrinking, and the voice mentions it once. Just raise your open palm to the camera: tracking resumes and you can continue. The pulse appears at every loss, the voice at most once every 10 minutes so that it does not annoy you.",
  ],
  "Физическая мышь в приоритете": [
    "Фізична миша в пріоритеті",
    "The physical mouse has priority",
  ],
  "Как только вы двигаете обычной мышью или тачпадом, жесты уступают управление на пару секунд. Убрали руку с мыши — жесты снова работают.": [
    "Щойно ви рухаєте звичайною мишею або тачпадом, жести поступаються керуванням на кілька секунд. Прибрали руку з миші — жести знову працюють.",
    "As soon as you move a real mouse or touchpad, gestures give up control for a couple of seconds. Take your hand off the mouse and gestures work again.",
  ],
  "Обучение — тренажёр жестов": [
    "Навчання — тренажер жестів",
    "Training: the gesture simulator",
  ],
  "Кнопка «Обучение» (появляется когда режим активен) или фраза «откалибруй жесты» открывает полноэкранную мини-игру с шариками. Это просто тренажёр — ничего не настраивает и не сохраняет, управление всегда работает одинаково. Шаг 1: наводитесь указательным на шар в центре. Шаг 2: тянетесь указательным до шариков по краям экрана — привыкаете доставать до углов. Шаг 3: наводитесь на красный, синий и жёлтый шар и лопаете каждый кулаком (кнопка «Обновить шарики» рассыпает новые). Шаг 4: лопаете шарики жестом 👍 (правый клик). Шаг 5: долистываете список двумя пальцами (скролл). В конце — «Молодец». Всю игру можно закрыть кнопкой «Прервать обучение».": [
    "Кнопка «Навчання» (з'являється, коли режим активний) або фраза «откалибруй жесты» відкриває повноекранну міні-гру з кульками. Це просто тренажер — нічого не налаштовує і не зберігає, керування завжди працює однаково. Крок 1: наводьтеся вказівним на кулю в центрі. Крок 2: тягнетеся вказівним до кульок по краях екрана — звикаєте діставати до кутів. Крок 3: наводьтеся на червону, синю та жовту кулю і лопаєте кожну кулаком (кнопка «Оновити кульки» розсипає нові). Крок 4: лопаєте кульки жестом 👍 (правий клік). Крок 5: догортуєте список двома пальцями (скрол). Наприкінці — «Молодець». Усю гру можна закрити кнопкою «Перервати навчання».",
    "The “Training” button (shown when the mode is on) or the phrase «откалибруй жесты» opens a full-screen mini-game with balls. It is only a simulator: it does not configure or save anything, and the controls always work the same way. Step 1: point your index finger at the ball in the center. Step 2: reach with your index finger for the balls at the edges of the screen, to get used to reaching the corners. Step 3: point at the red, blue and yellow balls and pop each one with your fist (the “New balls” button scatters new ones). Step 4: pop balls with the 👍 gesture (right click). Step 5: scroll a list to the end with two fingers. At the end you get a “Well done”. You can close the game at any time with “Stop training”.",
  ],
  "Голос работает параллельно": [
    "Голос працює паралельно",
    "Voice works at the same time",
  ],
  "Голосовые команды продолжают работать всё это время — можно одновременно управлять курсором рукой и говорить с ассистентом.": [
    "Голосові команди продовжують працювати весь цей час — можна одночасно керувати курсором рукою і говорити з асистентом.",
    "Voice commands keep working all this time, so you can move the cursor with your hand and talk to the assistant at once.",
  ],
  "Выключение": [
    "Вимкнення",
    "Turning it off",
  ],
  "Кнопка «Выключить» в разделе «Режимы» или фраза «выключи режим жестов». Камера сразу освобождается.": [
    "Кнопка «Вимкнути» в розділі «Режими» або фраза «выключи режим жестов». Камера одразу звільняється.",
    "The “Turn off” button in “Modes” or the phrase «выключи режим жестов». The camera is released at once.",
  ],
  "Опциональный ресурсоёмкий режим. Управление системным курсором рукой через веб-камеру (MediaPipe). Включается кнопкой «Режим жестов» в «Системных командах» или голосом.": [
    "Опціональний ресурсомісткий режим. Керування системним курсором рукою через веб-камеру (MediaPipe). Вмикається кнопкою «Режим жестів» у «Системних командах» або голосом.",
    "An optional mode that uses a lot of resources. Control the system cursor with your hand through a webcam (MediaPipe). Turn it on with the “Gesture mode” button in “System commands” or by voice.",
  ],
  "Управление курсором жестами через веб-камеру": [
    "Керування курсором жестами через веб-камеру",
    "Control the cursor with gestures through a webcam",
  ],
  "активен": [
    "активний",
    "active",
  ],
  "Обучение ": [
    "Навчання ",
    "Training ",
  ],
  " из": [
    " із",
    " of",
  ],
  "Обучение пройдено — жесты подстроены под вас.": [
    "Навчання пройдено — жести підлаштовано під вас.",
    "Training complete: the gestures are tuned to you.",
  ],
  "{instruction}. Следите за кружками.": [
    "{instruction}. Стежте за кружечками.",
    "{instruction}. Follow the circles.",
  ],
  "Указательный палец вытянут": [
    "Вказівний палець витягнутий",
    "Index finger extended",
  ],
  " — наводишь его кончиком, курсор (крупнее в 1,5×) становится в ту же точку экрана. Указал на угол кадра — курсор в углу.": [
    " — наводиш його кінчиком, курсор (більший у 1,5×) стає в ту саму точку екрана. Вказав на кут кадру — курсор у куті.",
    ": point with its tip and the cursor (1.5× larger) goes to the same point on the screen. Point at a corner of the frame and the cursor is in the corner.",
  ],
  "Указательный и средний вытянуты вместе": [
    "Вказівний і середній витягнуті разом",
    "Index and middle fingers extended together",
  ],
  " (знак «V») — курсор замирает, движение кисти вверх/вниз крутит колесо: ": [
    " (знак «V») — курсор завмирає, рух кисті вгору/вниз крутить колесо: ",
    " (the “V” sign): the cursor stops and moving your hand up or down turns the wheel: ",
  ],
  "скролл страницы": [
    "скрол сторінки",
    "page scroll",
  ],
  ". Палец вверх — страница вверх.": [
    ". Палець угору — сторінка вгору.",
    ". Finger up, page up.",
  ],
  "Сжал руку в кулак": [
    "Стиснув руку в кулак",
    "Hand closed into a fist",
  ],
  " (все пальцы, кроме большого) — левый клик там, где стоял курсор (пока сжимаешь, указательный опускается и курсор сам замирает). Держишь кулак и ведёшь рукой — перетаскивание. Разжал — отпустил.": [
    " (усі пальці, крім великого) — лівий клік там, де стояв курсор (поки стискаєш, вказівний опускається і курсор сам завмирає). Тримаєш кулак і ведеш рукою — перетягування. Розтиснув — відпустив.",
    " (all fingers except the thumb): a left click where the cursor was (as you close your hand, the index finger drops and the cursor stops by itself). Hold the fist and move your hand to drag. Open it to release.",
  ],
  "Кулак + большой палец в сторону": [
    "Кулак + великий палець убік",
    "Fist + thumb to the side",
  ],
  " (👍) — правый клик.": [
    " (👍) — правий клік.",
    " (👍): right click.",
  ],
  "Раскрытая ладонь": [
    "Розкрита долоня",
    "Open palm",
  ],
  " (все пальцы врозь, большой в сторону) — «ничего не делаю». Система тебя видит, но курсор стоит, клик и скролл не срабатывают — так спокойно переставляешь руку в удобное место между жестами.": [
    " (усі пальці нарізно, великий убік) — «нічого не роблю». Система тебе бачить, але курсор стоїть, клік і скрол не спрацьовують — так спокійно переставляєш руку в зручне місце між жестами.",
    " (all fingers spread, thumb to the side): “doing nothing”. The system sees you, but the cursor stays put and clicks and scrolling do not fire, so you can move your hand to a comfortable place between gestures.",
  ],
  "Убрал указательный / опустил руку / кулак": [
    "Прибрав вказівний / опустив руку / кулак",
    "Index finger folded / hand lowered / fist",
  ],
  " — курсор тоже замирает (клатч).": [
    " — курсор теж завмирає (клатч).",
    ": the cursor also stops (clutch).",
  ],
  "Тронул физическую мышь": [
    "Торкнувся фізичної миші",
    "Touched the physical mouse",
  ],
  " — жесты уступают на пару секунд, убрал руку — снова активны.": [
    " — жести поступаються на кілька секунд, прибрав руку — знову активні.",
    ": gestures give way for a couple of seconds; take your hand off and they are active again.",
  ],
  "Скрыть превью камеры": [
    "Сховати прев'ю камери",
    "Hide camera preview",
  ],
  "Показать превью камеры": [
    "Показати прев'ю камери",
    "Show camera preview",
  ],
  "Превью камеры с landmarks": [
    "Прев'ю камери з landmarks",
    "Camera preview with landmarks",
  ],
  "Отменить обучение": [
    "Скасувати навчання",
    "Cancel training",
  ],
  "Выключить": [
    "Вимкнути",
    "Turn off",
  ],
  "Режим включён. Раскрой ладонь к камере — так система тебя увидит": [
    "Режим увімкнено. Розкрий долоню до камери — так система тебе побачить",
    "The mode is on. Open your palm to the camera so that the system can see you",
  ],
  "Один указательный палец, ладонь к камере": [
    "Один вказівний палець, долоня до камери",
    "Index finger only, palm to the camera",
  ],
  "Тот же указательный — тянемся им до краёв экрана": [
    "Той самий вказівний — тягнемося ним до країв екрана",
    "The same index finger: reach for the edges of the screen",
  ],
  "Наводишься указательным, потом сжимаешь всё в кулак": [
    "Наводишся вказівним, потім стискаєш усе в кулак",
    "Point with the index finger, then close your hand into a fist",
  ],
  "Кулак + большой палец в сторону (жест «класс»)": [
    "Кулак + великий палець убік (жест «клас»)",
    "Fist + thumb to the side (the “thumbs up” gesture)",
  ],
  "Указательный и средний вместе, ведёшь кистью вниз": [
    "Вказівний і середній разом, ведеш кистю вниз",
    "Index and middle fingers together, move your hand down",
  ],
  "красный": [
    "червону",
    "red",
  ],
  "синий": [
    "синю",
    "blue",
  ],
  "жёлтый": [
    "жовту",
    "yellow",
  ],
  "Обучение жестам": [
    "Навчання жестам",
    "Gesture training",
  ],
  "Наведись": [
    "Наведися",
    "Point",
  ],
  "Края": [
    "Краї",
    "Edges",
  ],
  "Кулак": [
    "Кулак",
    "Fist",
  ],
  "Скролл": [
    "Скрол",
    "Scroll",
  ],
  " Прервать обучение": [
    " Перервати навчання",
    " Stop training",
  ],
  "Режим жестов включён. Раскрой ладонь к камере, потом наведись указательным на шар и сожми кулак — так мы убедимся, что руку видно, и начнём.": [
    "Режим жестів увімкнено. Розкрий долоню до камери, потім наведися вказівним на кулю і стисни кулак — так ми переконаємося, що руку видно, і почнемо.",
    "Gesture mode is on. Open your palm to the camera, then point at the ball with your index finger and make a fist. That way we make sure your hand is visible, and we start.",
  ],
  "Отлично! Ждём камеру…": [
    "Чудово! Чекаємо на камеру…",
    "Great! Waiting for the camera…",
  ],
  "Наведись указательным на шар в центре и держи руку спокойно пару секунд.": [
    "Наведися вказівним на кулю в центрі й тримай руку спокійно кілька секунд.",
    "Point your index finger at the ball in the center and hold your hand still for a couple of seconds.",
  ],
  "Разведи руку ШИРОКО: тянись указательным к каждому шару у самого края — вправо до предела, влево, вверх, вниз. Двигай всю руку, не только палец.": [
    "Розведи руку ШИРОКО: тягнися вказівним до кожної кулі біля самого краю — праворуч до межі, ліворуч, угору, вниз. Рухай усією рукою, не лише пальцем.",
    "Reach WIDE: stretch your index finger to each ball at the very edge, all the way right, left, up and down. Move your whole arm, not just the finger.",
  ],
  "Наведись на ": [
    "Наведися на ",
    "Point at the ",
  ],
  " шар и сожми кулак — он лопнет. Повтори с каждым.": [
    " кулю і стисни кулак — вона лопне. Повтори з кожною.",
    " ball and make a fist: it will pop. Repeat with each one.",
  ],
  " Обновить шарики": [
    " Оновити кульки",
    " New balls",
  ],
  "Покажи «класс» (👍), наведясь на шар — правый клик его лопнет. Лопни все три.": [
    "Покажи «клас» (👍), навівшись на кулю — правий клік її лопне. Лопни всі три.",
    "Show a “thumbs up” (👍) while pointing at a ball: the right click will pop it. Pop all three.",
  ],
  "Подними указательный и средний вместе, веди кистью вниз — долистай список до конца.": [
    "Підніми вказівний і середній разом, веди кистю вниз — догортай список до кінця.",
    "Raise your index and middle fingers together and move your hand down to scroll the list to the end.",
  ],
  "Строка ": [
    "Рядок ",
    "Line ",
  ],
  "Отлично, долистал!": [
    "Чудово, догортав!",
    "Great, you reached the end!",
  ],
  "…листай сюда…": [
    "…гортай сюди…",
    "…scroll here…",
  ],
  "Обучение пройдено. Управление подстроено под тебя.": [
    "Навчання пройдено. Керування підлаштовано під тебе.",
    "Training complete. The controls are tuned to you.",
  ],
  "шар": [
    "куля",
    "ball",
  ],
} satisfies PhraseTable;
