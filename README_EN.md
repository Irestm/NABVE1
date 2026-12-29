# NABVE — NEURAL ASSISTANT BROWSER VERSION 1

GitHub: https://github.com/Irestm/NABVE1

Download the built app (v0.3.2): [Windows .exe](https://github.com/Irestm/NABVE1/releases/download/v0.3.2/NABVE1.Setup.0.3.2.exe) · [Linux .AppImage](https://github.com/Irestm/NABVE1/releases/download/v0.3.2/NABVE1-0.3.2.AppImage) · [all releases](https://github.com/Irestm/NABVE1/releases) — install instructions in [INSTALL.md](INSTALL.md) (Russian-only for now).

This README describes the current code. Some features (the Ukrainian and English interface, diagnostics, backups) came after v0.3.2 and need a run from source.

For developers (in Russian): [architecture](docs/ARCHITECTURE.md) · [making changes](docs/DEVELOPMENT.md).

A local, single-user voice assistant ("Jarvis"): a FastAPI backend + an Electron/React interface, with hybrid AI (a local on-device model plus cloud providers as fallback) and a set of modules for controlling the computer.

---

## How it works

### The voice loop
`wake word → speech recognition → command → response`

1. The **wake word** ("привет", "эй джарвис" or "ассистент"; you can add your own) wakes the loop — it's always listening in the background.
2. **Rules** (`core/voice/intent/`) try to parse the phrase without AI first — fast and reliable for common commands (open/shutdown/restart/windows/media/planner/"what can you do").
3. If no rule matches, the phrase goes to the **AI classifier**, which decides whether it's a command or an ordinary question and extracts parameters.
4. The reply is spoken aloud (Silero/Piper), shaped by the **communication style** chosen during onboarding (affects both the wording and the voice's tempo/pitch).

### Local model + cloud
If the machine has an NVIDIA GPU (4GB+ VRAM), a **local model** (Qwen2.5, via a local [Ollama](https://ollama.com) server) is loaded and used for simple requests — fast, private, no internet required. It's unloaded from VRAM after 5 minutes of idling and reloaded on demand.

All AI requests go through a single provider router (`modules/ai_bridge/providers`): a local Ollama model plus official APIs with your own keys (Claude, OpenAI, Gemini, DeepSeek, Groq). The fallback order and which providers are enabled are configured on the "AI providers" page (or in `data/providers.yaml`); when a provider is unavailable, rate-limited or rejects its key, the assistant moves on to the next one.

> ⚠️ **Experimental, use at your own risk:** the browser chain (driving the Gemini/ChatGPT/DeepSeek/Grok web apps through Playwright) is disabled by default and may violate those services' terms of use. Enable it manually on the "AI providers" page.

### "Open X" — resolving games and apps
Speech recognition often garbles names ("dead sells" instead of Dead Cells). The assistant scans what's actually installed (shortcuts/`.desktop` entries, Steam libraries), builds a short list of plausible matches, and hands it to the AI to pick from along with a confidence score. Confident — opens it right away; unsure — asks "Did you mean …?" first.

### Mood-based music and video
"Play some music" with nothing else specified prompts "What's your mood today?", picks a track/video based on the answer, and opens a YouTube search for it. Naming something specific up front ("open a video of cats") skips the question entirely.

### Planner
"Remind me to call mom on Friday" — the assistant works out what and when (including relative phrasing like "tomorrow" or "in an hour"), adds it to the calendar, and announces it out loud ahead of time. A dedicated "Planner" tab in the UI shows a month calendar, an upcoming-events list, and manual add/delete.

### Stop word
Set up during onboarding. Say it, and the assistant stops responding to anything and just waits in the background. Say the same word again, and it's active once more.

### Languages
The assistant understands and speaks Russian, Ukrainian and English, and replies in the language of your phrase. The interface language is chosen separately in "Settings → Profile". The first-run window is Russian-only.

### Flashcard sets
The "Learning" section: paste a word list or build a set with Claude, then study it with flashcards, learn mode, tests and matching. Missed words gather in their own list, and daily sessions add up to a streak. Russian, Ukrainian and English are voiced on your computer; words in other languages are sent to Google Translate when you press the voice button.

### Teleprompter
The "Teleprompter" section: paste a text or open a file (TXT, MD, HTML, DOCX, ODT) and it scrolls at the speed you choose. It has mirroring, markers, a countdown, a transparent always-on-top window and a copy for a second screen.

### Quick access
A panel under the main menu on the left: use “+” to pin a game, a command, a card, a word set or any section. Drag to reorder.

### Power, diagnostics, backups
"Settings → Power" covers battery saving and unloading idle models. "Settings → Diagnostics" shows service states, builds a report archive for the developer (it is never sent by itself) and creates and restores database backups.

### Personal profile (set up on first run)
What to call you, what to call itself, communication style (polite / down-to-earth / aggressive / calm / with swearing / friendly / formal / humorous / philosophical — affects both wording and the voice's tempo), voice (9 options, including a random one), and the stop word.

---

## Connecting AI

NABVE works with a local model (Ollama) and with cloud providers using your own
keys. Order and enabled providers are configured on the **"AI providers"**
page. The Claude integration — **NABVE — Powered by Claude** — is used with
Anthropic's permission under the conditions in
[docs/ANTHROPIC_APPROVAL.md](docs/ANTHROPIC_APPROVAL.md).

### Claude: two ways to connect

**1. Claude subscription (through your own Claude CLI)**

1. Install the Claude CLI following the official guide: <https://code.claude.com/docs/en/setup>
   (Linux/macOS: `curl -fsSL https://claude.ai/install.sh | bash`).
2. Run `claude` in a terminal and sign in with your Claude account.
3. In NABVE: "AI providers" → Claude → **"Subscription"** → "Check".

NABVE only launches your CLI (`claude -p … --output-format json`) and never
reads, stores or transmits your tokens or login credentials.

**2. Anthropic API key**

1. Sign up at <https://console.anthropic.com> and add credits (pay as you go).
2. Under **API Keys** click **Create Key** and copy the key.
3. In NABVE: "AI providers" → Claude → **"API key"** → paste → "Save". The key
   is stored only in your computer's system secret store (or set the
   `ANTHROPIC_API_KEY` environment variable).

### Other providers (your own key)

| Provider | Where to get a key |
|---|---|
| Gemini (free tier available) | <https://aistudio.google.com> → Get API key |
| OpenAI | <https://platform.openai.com/api-keys> |
| DeepSeek | <https://platform.deepseek.com> → API keys |
| Groq (fast free tier) | <https://console.groq.com> → API Keys |
| Ollama (local, no key) | <https://ollama.com/download> — installed by the auto-installer |

### Terms of use

- The project is licensed **for non-commercial use only** and must remain free
  — see [LICENSE](LICENSE).
- Claude must not be used for anything that breaks the law of your country or
  violates Anthropic's [Usage Policy](https://www.anthropic.com/legal/aup) and
  [Consumer Terms](https://www.anthropic.com/legal/consumer-terms).
- Separate microservices unrelated to Anthropic's products (e.g. a VPN) may be
  distributed under other terms.

## Voice commands

| Say this | What happens |
|---|---|
| "Open steam" / "launch dead sells" | Opens the app/game (tolerates speech-recognition garbling) |
| "Play some music" / "open a video of cats" | Asks about your mood, or opens a YouTube search for the named topic right away |
| "Remind me to buy milk tomorrow morning" | Adds it to the planner, announces it out loud ahead of time |
| "What can you do?" / "help" | Describes its own capabilities |
| "Shut down the computer" / "restart the computer" | Shuts down/restarts (with confirmation) |
| "Show the window" / "hide the window" | Controls the UI window |
| "Let's play chess" | A game by voice or mouse |
| "Turn on gesture mode" | Moves the cursor with your hand through the webcam |
| "‹stop word›" | Pauses/resumes reacting to voice |
| "stop"/"quiet" while it's talking | Interrupts the current reply (barge-in) |
| Any ordinary question | Answered like a regular AI |

Plus: weather, timers, delayed commands, a fitness diary, meeting recording, discussion mode, Spotify and YouTube, Telegram and Gmail, LibreOffice/MS Office, Figma, Blender, WordPress, passwords, web search, files — see `modules/`.

---

## Running it

**Regular users** who just want to install and run the packaged app (no
manual Python/venv/pip): grab the installer (`.exe` for Windows or
`.AppImage` for Linux) and see [INSTALL.md](INSTALL.md) — Russian-only for
now, since that's this project's primary audience, but the gist is: first
launch installs everything it needs silently in the background, no
terminal involved. The rest of this section is the from-source setup, for
developers/contributors.

### Docker — one command
```bash
cp .env.example .env   # once; adjust UID/GID if `id -u` isn't 1000
docker compose up
```
The first build is slow (LibreOffice, Chromium for Playwright, Python deps); after that every layer is cached and
`docker compose up` rebuilds in seconds. The container log prints a `http://127.0.0.1:8756/?token=…` link — open it in
a browser once (the token is remembered). Data lives in `./data` and `./logs` on the host.

- Local model in a container: `docker compose --profile ollama up` — the backend reaches it by service name
  (`http://ollama:11434`, the `ASSISTANT_OLLAMA_URL` variable). An Ollama running directly on the host on `127.0.0.1`
  isn't reachable from the container — use the profile or set your own `ASSISTANT_OLLAMA_URL`. GPU: add `-f docker-compose.gpu.yml` (needs
  nvidia-container-toolkit).
- Development without rebuilds: `docker compose -f docker-compose.yml -f docker-compose.dev.yml up` mounts `core/`,
  `modules/`, `scripts/` from the host.
- The container runs without `privileged` and without host networking: the port is published only on
  `127.0.0.1:8756`, only `/dev/snd` and `/dev/dri` are passed through, and the host's X11/D-Bus/PulseAudio are reached
  through bind-mounted sockets (OS control, notifications, microphone). Connecting a phone over the LAN QR code doesn't
  work under Docker — use the native setup for that.
- Don't run it alongside the native setup (`npm run dev`): both bind port 8756.

### Requirements
- Python 3.12, Node.js 18+
- A microphone and speakers/headphones for speech I/O
- Optional: an NVIDIA GPU (4GB+ VRAM) for the local model
- System packages (Linux): `python3-tk python3-dev wmctrl xdotool brightnessctl playerctl power-profiles-daemon libnotify-bin libreoffice ffmpeg tesseract-ocr tesseract-ocr-rus stockfish`
- Webcam gesture mode (modules/gesture_control, opt-in): needs a working camera (/dev/video0 on Linux — your user must be in the `video` group, which the brightnessctl setup already adds you to) and an X11 session (cursor control uses Xlib). `mediapipe` + `opencv-contrib-python` come via requirements.txt; the hand-landmark model downloads once on first use.
- `stockfish` is only needed for voice chess games (`modules/board_games`, "let's play a game of chess"); Russian draughts works with no system packages — py-draughts's engine is pure Python.
- `brightnessctl` powers voice screen-brightness control with real backlight adjustment. Its apt package ships a udev rule granting the `video` group write access to `/sys/class/backlight`, but you still have to add yourself to that group: `sudo usermod -aG video $USER`, then log out and back in. Without `brightnessctl` (or without that group) the adapter falls back to `xrandr --brightness`, a software gamma dim only (backlight power unchanged).
- Optional, for voice-driven UI actions (`modules/ui_automation` — "click X"/"type Y" in whatever app currently has focus):
  - Desktop apps: `sudo apt-get install python3-gi gir1.2-atspi-2.0`, then enable your desktop's accessibility bus (GNOME: Settings → Accessibility) and, for JetBrains IDEs specifically, that IDE's own **Settings → Appearance & Behavior → Accessibility → Support screen readers** — a separate toggle from the DE-wide one. See `scripts/atspi_smoke_test.py` to check whether a given app's UI is actually visible to AT-SPI before relying on this.
  - Chrome/Chromium tabs: launch the browser with `--remote-debugging-port=9222` (a dedicated shortcut/alias — this can't be attached to an already-running browser afterward). Override the port with `ASSISTANT_CHROME_CDP_PORT` if 9222 is taken.

### Backend
```bash
# pinned, hash-checked versions; torch is the CPU build (for Silero TTS):
pip install --require-hashes --extra-index-url https://download.pytorch.org/whl/cpu -r requirements-cpu.lock
# for development (tests, ruff, mypy, pre-commit) — instead of the line above:
# pip install --require-hashes --extra-index-url https://download.pytorch.org/whl/cpu -r requirements-dev.lock
# one-time, for the cloud AI providers:
playwright install chromium

python -m core.watchdog
```
The server comes up on `http://127.0.0.1:8756` (port configurable via `ASSISTANT_PORT`). `watchdog` supervises the process and restarts it if it crashes.

#### Dependencies and lock files
`requirements.txt` and `requirements-dev.txt` hold the hand-edited version ranges. Everything is installed from lock files with exact versions and hashes (built with [uv](https://docs.astral.sh/uv/), universal for Linux/Windows/macOS, Python 3.12+):
- `requirements-cpu.lock` — the app installer, Docker, manual installs; torch is the CPU build;
- `requirements-dev.lock` — the same plus development tools, installed by CI;
- `requirements.lock` — torch's CUDA build from PyPI, for manual installs with an NVIDIA GPU (then without `--extra-index-url`);
- `requirements-cuda.lock` — cuBLAS 12 for speech recognition on an NVIDIA GPU, installed on top of any of them: `pip install --require-hashes -r requirements-cuda.lock` (the app installer does this itself when it finds a GPU).

Updating: edit `requirements*.txt` and run `scripts/deps/lock.sh` (needs `uv` in `.venv`: `pip install uv`). The script keeps already pinned versions and changes only what the edit requires. To bump everything use `scripts/deps/lock.sh --upgrade`, a single library — `scripts/deps/lock.sh --upgrade-package anthropic`. Afterwards run the full test suite and commit the `*.txt` and `*.lock` files together.

### Frontend (desktop app)
```bash
cd frontend
npm install
npm run dev        # development (Vite + Electron)
npm run build      # production build
npm run package    # build an installer (electron-builder)
```

### Useful environment variables
| Variable | Purpose |
|---|---|
| `ASSISTANT_WAKE_WORD` | An extra wake word (default "ассистент") |
| `ASSISTANT_HOST` / `ASSISTANT_PORT` / `ASSISTANT_BIND_HOST` | Server address and port |
| `ASSISTANT_WHISPER_MODEL` | Speech-recognition model size (`small` by default) |
| `ASSISTANT_SILERO_SPEAKER` | Default voice (can also be changed in settings) |
| `PORCUPINE_ACCESS_KEY` | Offline wake-word engine (optional) |
| `GROQ_API_KEY` | Free fast AI tier ahead of the cloud chain (optional) |
| `TELEGRAM_NOTIFY_BOT_TOKEN` / `TELEGRAM_NOTIFY_CHAT_ID` | Outbound Telegram notifications (battery, reminders, plugins awaiting review) — optional |

The full list with defaults is in `.env.example`. An invalid value stops startup and names the variable.

Data lives locally under `data/`. Profile facts are encrypted; passwords and API keys are kept in the system secret store. The calendar, history, food diary and meeting recordings are **not encrypted**.
