# Разработка

Установка и запуск — в [README_RU.md](../README_RU.md#запуск), устройство — в [ARCHITECTURE.md](ARCHITECTURE.md).

## Проверки

Те же, что запускает CI (`.github/workflows/ci.yml`):

```bash
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
bash scripts/quality/check_no_comments.sh
.venv/bin/python -m pytest -q -p no:cacheprovider tests

cd frontend
npm run check:api
npm run typecheck
npm run lint
npm test
```

Хуки перед коммитом и пушем: `.venv/bin/pre-commit install`.

Тесты не трогают ваши данные: `tests/conftest.py` уводит `data/` и `logs/` во временную папку.

## Правила кода

- Явные типы, строки до 120 символов, без комментариев в коде (докстринги Python можно).
- Новая функция — отдельный модуль в `modules/`, а не правки по всему проекту.
- Широкий `except` пишет `logger.exception`.
- Новая библиотека — только если без неё нельзя; после правки `requirements*.txt` запустите `scripts/deps/lock.sh`.

## Частые задачи

**Новая голосовая команда.** Обработчик в `modules/<имя>/handlers.py`, регистрация через `register_commands`, фразы на
трёх языках в подходящем файле `core/voice/intent/`. Кнопка в интерфейсе — запись в `core/command_ui_metadata.py` и
перевод её названия в `frontend/src/i18n/phrases/server.ts`.

**Изменился эндпоинт или модель ответа.** `cd frontend && npm run gen:api`, затем закоммитить `openapi.json` и
`src/api/generated.ts`. Устаревший контракт не пройдёт CI.

**Новая таблица или столбец.** Шаг миграции в модуле, который владеет таблицей. Старые шаги не менять.

**Новый текст в интерфейсе.** `t("Русская фраза")` и строка с украинским и английским в `src/i18n/phrases/<раздел>.ts`.

## Запуск рядом с рабочей копией

Свои папки и порт, чтобы не задеть данные и приложение:

```bash
ASSISTANT_DATA_DIR=/tmp/nabve/data ASSISTANT_LOGS_DIR=/tmp/nabve/logs ASSISTANT_PORT=8798 \
ASSISTANT_VOICE_AUTOSTART=false .venv/bin/python -m uvicorn core.main:app --host 127.0.0.1 --port 8798
```

## Релиз

Тег вида `v1.2.3` запускает `.github/workflows/release.yml`: он собирает `.exe` и `.AppImage` и создаёт GitHub Release.
Версия берётся из `frontend/package.json`.
