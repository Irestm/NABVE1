import { app } from "electron";
import { spawn, SpawnOptionsWithoutStdio } from "node:child_process";
import { createWriteStream } from "node:fs";
import fs from "node:fs/promises";
import https from "node:https";
import path from "node:path";
import { verifyFileSha256 } from "./fileHash";

const SETUP_SCHEMA_VERSION = 9;

const PYTHON_MIN_MAJOR = 3;
const PYTHON_MIN_MINOR = 12;
const TORCH_CPU_INDEX_URL = "https://download.pytorch.org/whl/cpu";

const SILERO_WEIGHTS_URL =
  "https://huggingface.co/imperialwool/silero-model-v3-ru/resolve/322a2f72781514830a013088c0727f2cdb07620a/model.pt";
const SILERO_WEIGHTS_SHA256 = "cf60b47ec8a9c31046021d2d14b962ea56b8a5bf7061c98accaaaca428522f85";

const LINUX_APT_PACKAGES = [
  "python3-venv",
  "python3-pip",
  "python3-tk",
  "python3-dev",
  "wmctrl",
  "xdotool",
  "brightnessctl",
  "playerctl",
  "power-profiles-daemon",
  "libnotify-bin",
  "libreoffice",
  "ffmpeg",
  "tesseract-ocr",
  "tesseract-ocr-rus",
  "stockfish",
  "libportaudio2",
  "xvfb",
];

const WINGET_PACKAGES = [
  "TheDocumentFoundation.LibreOffice",
  "Gyan.FFmpeg",
  "UB-Mannheim.TesseractOCR",
  "Stockfish.Stockfish",
  "Ollama.Ollama",
];

const PYTHON_INSTALLER_VERSION = "3.12.10";
const PYTHON_INSTALLER_URL = `https://www.python.org/ftp/python/${PYTHON_INSTALLER_VERSION}/python-${PYTHON_INSTALLER_VERSION}-amd64.exe`;
const PYTHON_INSTALLER_SHA256 = "67b5635e80ea51072b87941312d00ec8927c4db9ba18938f7ad2d27b328b95fb";

export interface SetupProgress {
  step: string;
  percent: number;
}

interface SetupState {
  schemaVersion: number;
  stockfishPath: string | null;
}

function userDataDir(): string {
  return app.getPath("userData");
}

export function venvDir(): string {
  return path.join(userDataDir(), "venv");
}

export function venvPythonBin(): string {
  return process.platform === "win32"
    ? path.join(venvDir(), "Scripts", "python.exe")
    : path.join(venvDir(), "bin", "python3");
}

export function packagedDataDir(): string {
  return path.join(userDataDir(), "data");
}

export function packagedLogsDir(): string {
  return path.join(userDataDir(), "logs");
}

export function backendResourcesDir(): string {
  return path.join(process.resourcesPath, "backend");
}

function setupStatePath(): string {
  return path.join(userDataDir(), "setup_state.json");
}

function setupLogPath(): string {
  return path.join(packagedLogsDir(), "setup.log");
}

async function readSetupState(): Promise<SetupState | null> {
  try {
    const raw = await fs.readFile(setupStatePath(), "utf-8");
    return JSON.parse(raw) as SetupState;
  } catch {
    return null;
  }
}

async function writeSetupState(state: SetupState): Promise<void> {
  await fs.writeFile(setupStatePath(), JSON.stringify(state, null, 2), "utf-8");
}

export async function needsSetup(): Promise<boolean> {
  const state = await readSetupState();
  return state === null || state.schemaVersion !== SETUP_SCHEMA_VERSION;
}

export async function readStockfishPath(): Promise<string | null> {
  const state = await readSetupState();
  return state?.stockfishPath ?? null;
}

async function appendSetupLog(text: string): Promise<void> {
  await fs.mkdir(packagedLogsDir(), { recursive: true });
  await fs.appendFile(setupLogPath(), text.endsWith("\n") ? text : `${text}\n`, "utf-8");
}

interface CommandResult {
  stdout: string;
  stderr: string;
}

class CommandError extends Error {
  constructor(
    message: string,
    public readonly exitCode: number | null,
  ) {
    super(message);
  }
}

function runCommand(
  label: string,
  command: string,
  args: string[],
  options: SpawnOptionsWithoutStdio = {},
): Promise<CommandResult> {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, {
      windowsHide: true,
      ...options,
    });
    let stdout = "";
    let stderr = "";
    child.stdout?.on("data", (chunk: Buffer) => {
      stdout += chunk.toString();
    });
    child.stderr?.on("data", (chunk: Buffer) => {
      stderr += chunk.toString();
    });
    child.on("error", (error) => {
      void appendSetupLog(`[${label}] failed to start: ${String(error)}`);
      reject(error);
    });
    child.on("exit", (code) => {
      void appendSetupLog(`[${label}] $ ${command} ${args.join(" ")}\n(exit ${code})\n${stdout}\n${stderr}`);
      if (code === 0) {
        resolve({ stdout, stderr });
      } else {
        reject(
          new CommandError(
            `${label}: "${command} ${args.join(" ")}" exited with code ${code}\n${stderr.slice(-2000)}`,
            code,
          ),
        );
      }
    });
  });
}

function parsePythonVersion(versionOutput: string): [number, number] | null {
  const match = /Python (\d+)\.(\d+)\.\d+/.exec(versionOutput);
  if (!match) {
    return null;
  }
  return [Number(match[1]), Number(match[2])];
}

async function findSystemPython(): Promise<string | null> {
  const candidates = process.platform === "win32" ? ["python", "python3"] : ["python3"];
  for (const candidate of candidates) {
    try {
      const { stdout, stderr } = await runCommand(`python-version-check:${candidate}`, candidate, ["--version"]);
      const parsed = parsePythonVersion(stdout || stderr);
      if (parsed && (parsed[0] > PYTHON_MIN_MAJOR || (parsed[0] === PYTHON_MIN_MAJOR && parsed[1] >= PYTHON_MIN_MINOR))) {
        return candidate;
      }
    } catch {
    }
  }
  return null;
}

async function findWindowsPythonAfterInstall(): Promise<string | null> {
  const base = path.join(process.env.LOCALAPPDATA ?? "", "Programs", "Python");
  try {
    const entries = await fs.readdir(base);
    const match = entries.find((name) => /^Python3\d\d$/.test(name));
    if (!match) {
      return null;
    }
    const candidate = path.join(base, match, "python.exe");
    await fs.access(candidate);
    return candidate;
  } catch {
    return null;
  }
}

async function findFileRecursive(dir: string, pattern: RegExp, maxDepth: number): Promise<string | null> {
  if (maxDepth < 0) {
    return null;
  }
  let entries: import("node:fs").Dirent[];
  try {
    entries = await fs.readdir(dir, { withFileTypes: true });
  } catch {
    return null;
  }
  for (const entry of entries) {
    const full = path.join(dir, entry.name);
    if (entry.isFile() && pattern.test(entry.name)) {
      return full;
    }
    if (entry.isDirectory()) {
      const found = await findFileRecursive(full, pattern, maxDepth - 1);
      if (found) {
        return found;
      }
    }
  }
  return null;
}

async function findWindowsStockfishAfterInstall(): Promise<string | null> {
  const base = path.join(process.env.LOCALAPPDATA ?? "", "Microsoft", "WinGet", "Packages");
  const entries = await fs.readdir(base).catch(() => [] as string[]);
  const packageDir = entries.find((name) => name.startsWith("Stockfish.Stockfish_"));
  if (!packageDir) {
    return null;
  }
  return findFileRecursive(path.join(base, packageDir), /^stockfish.*\.exe$/i, 3);
}

async function hasNvidiaGpu(): Promise<boolean> {
  try {
    await runCommand("nvidia-smi", "nvidia-smi", ["-L"]);
    return true;
  } catch {
    return false;
  }
}

async function installLinuxSystemPackages(): Promise<void> {
  const user = process.env.USER ?? "";
  const addToVideoGroup = /^[a-z_][a-z0-9_-]*$/.test(user)
    ? ` && { usermod -aG video ${user} || true; }`
    : "";
  const script = `apt-get install -y ${LINUX_APT_PACKAGES.join(" ")}${addToVideoGroup}`;
  await runCommand("apt-get install", "pkexec", ["sh", "-c", script], {
    env: { ...process.env, DEBIAN_FRONTEND: "noninteractive" },
  });
}

const WINGET_SOURCE = "winget";

const WINGET_SOURCE_DATA_MISSING_CODE = 2316632079;

async function installWindowsPackages(): Promise<void> {
  for (const id of WINGET_PACKAGES) {
    try {
      await installWindowsPackage(id);
    } catch (error) {
      void appendSetupLog(`[winget install ${id}] non-fatal, continuing without it: ${String(error)}`);
    }
  }
}

async function installWindowsPackage(id: string, retriedAfterSourceReset = false): Promise<void> {
  try {
    await runCommand(`winget install ${id}`, "winget", [
      "install",
      "--id",
      id,
      "-e",
      "--source",
      WINGET_SOURCE,
      "--silent",
      "--accept-package-agreements",
      "--accept-source-agreements",
    ]);
  } catch (error) {
    if (
      retriedAfterSourceReset ||
      !(error instanceof CommandError) ||
      error.exitCode !== WINGET_SOURCE_DATA_MISSING_CODE
    ) {
      throw error;
    }
    await runCommand("winget source reset", "winget", ["source", "reset", "--force"]);
    await installWindowsPackage(id, true);
  }
}

async function installWindowsPython(onProgress: (fraction: number) => void): Promise<void> {
  const installerPath = path.join(userDataDir(), `python-${PYTHON_INSTALLER_VERSION}-amd64.exe`);
  await downloadFile(PYTHON_INSTALLER_URL, installerPath, PYTHON_INSTALLER_SHA256, onProgress);
  try {
    await runCommand("python.org installer", installerPath, [
      "/quiet",
      "InstallAllUsers=0",
      "PrependPath=1",
      "Include_launcher=0",
    ]);
  } finally {
    await fs.rm(installerPath, { force: true });
  }
}

const MAX_DOWNLOAD_REDIRECTS = 10;

function fetchToFile(
  url: string,
  destPath: string,
  redirectsLeft: number,
  onProgress?: (fraction: number) => void,
): Promise<void> {
  return new Promise((resolve, reject) => {
    const request = https.get(url, (response) => {
      const redirect = response.headers.location;
      if (response.statusCode && [301, 302, 303, 307, 308].includes(response.statusCode) && redirect) {
        response.resume();
        if (redirectsLeft <= 0) {
          reject(new Error(`Download failed: ${url} -> too many redirects`));
          return;
        }
        const nextUrl: string = new URL(redirect, url).toString();
        fetchToFile(nextUrl, destPath, redirectsLeft - 1, onProgress).then(resolve, reject);
        return;
      }
      if (response.statusCode !== 200) {
        response.resume();
        reject(new Error(`Download failed: ${url} -> HTTP ${response.statusCode}`));
        return;
      }
      const total = Number(response.headers["content-length"] ?? 0);
      let received = 0;
      const file = createWriteStream(destPath);
      response.on("data", (chunk: Buffer) => {
        received += chunk.length;
        if (total > 0 && onProgress) {
          onProgress(received / total);
        }
      });
      response.on("aborted", () => {
        file.destroy();
        reject(new Error(`Download failed: ${url} -> connection aborted`));
      });
      response.on("error", (error: Error) => {
        file.destroy();
        reject(error);
      });
      response.pipe(file);
      file.on("finish", () => file.close(() => resolve()));
      file.on("error", reject);
    });
    request.on("error", reject);
  });
}

async function downloadFile(
  url: string,
  destPath: string,
  expectedSha256: string,
  onProgress?: (fraction: number) => void,
): Promise<void> {
  const partialPath = `${destPath}.part`;
  await fs.rm(partialPath, { force: true });
  try {
    await fetchToFile(url, partialPath, MAX_DOWNLOAD_REDIRECTS, onProgress);
    await verifyFileSha256(partialPath, expectedSha256);
    await fs.rename(partialPath, destPath);
  } catch (error: unknown) {
    await fs.rm(partialPath, { force: true }).catch(() => undefined);
    throw error;
  }
}

async function writeLinuxDesktopEntry(): Promise<void> {
  const execPath = process.env.APPIMAGE || process.execPath;
  const iconsDir = path.join(process.env.HOME ?? "", ".local", "share", "icons");
  const appsDir = path.join(process.env.HOME ?? "", ".local", "share", "applications");
  await fs.mkdir(iconsDir, { recursive: true });
  await fs.mkdir(appsDir, { recursive: true });

  const bundledIcon = path.join(process.resourcesPath, "icon.png");
  const iconDest = path.join(iconsDir, "nabve1.png");
  await fs.copyFile(bundledIcon, iconDest).catch(() => {
  });

  const desktopEntry = [
    "[Desktop Entry]",
    "Type=Application",
    "Name=NABVE1",
    "Comment=Локальный голосовой ассистент",
    `Exec="${execPath}" %U`,
    `Icon=${iconDest}`,
    "Terminal=false",
    "Categories=Utility;",
  ].join("\n");
  await fs.writeFile(path.join(appsDir, "nabve1.desktop"), `${desktopEntry}\n`, "utf-8");
}

export async function runSetup(onProgress: (progress: SetupProgress) => void): Promise<void> {
  await fs.mkdir(userDataDir(), { recursive: true });
  await fs.mkdir(packagedDataDir(), { recursive: true });
  await fs.mkdir(packagedLogsDir(), { recursive: true });
  await appendSetupLog(`--- setup started ${new Date().toISOString()} ---`);

  let stockfishPath: string | null = null;

  onProgress({ step: "Проверяю Python...", percent: 5 });
  let pythonBin = await findSystemPython();

  if (process.platform === "linux") {
    onProgress({ step: "Устанавливаю системные пакеты (нужен пароль)...", percent: 15 });
    await installLinuxSystemPackages();
    if (!pythonBin) {
      pythonBin = await findSystemPython();
    }
  } else if (process.platform === "win32") {
    if (!pythonBin) {
      onProgress({ step: "Скачиваю Python...", percent: 8 });
      await installWindowsPython((fraction) => {
        onProgress({ step: "Скачиваю Python...", percent: 8 + Math.round(fraction * 7) });
      });
      pythonBin = (await findSystemPython()) ?? (await findWindowsPythonAfterInstall());
    }
    onProgress({ step: "Устанавливаю системные пакеты...", percent: 15 });
    await installWindowsPackages();
    stockfishPath = await findWindowsStockfishAfterInstall();
  }

  if (!pythonBin) {
    throw new Error(`Не удалось найти или установить Python ${PYTHON_MIN_MAJOR}.${PYTHON_MIN_MINOR}+`);
  }

  onProgress({ step: "Создаю окружение Python...", percent: 30 });
  await runCommand("venv", pythonBin, ["-m", "venv", venvDir()]);

  const venvPython = venvPythonBin();
  const requirementsPath = path.join(backendResourcesDir(), "requirements-cpu.lock");

  onProgress({ step: "Устанавливаю зависимости (это может занять пару минут)...", percent: 45 });
  await runCommand("pip install requirements", venvPython, [
    "-m",
    "pip",
    "install",
    "--require-hashes",
    "--extra-index-url",
    TORCH_CPU_INDEX_URL,
    "-r",
    requirementsPath,
  ]);

  if (await hasNvidiaGpu()) {
    onProgress({ step: "Подключаю видеокарту...", percent: 65 });
    const cudaRequirementsPath = path.join(backendResourcesDir(), "requirements-cuda.lock");
    await runCommand("pip install cuda", venvPython, [
      "-m",
      "pip",
      "install",
      "--require-hashes",
      "-r",
      cudaRequirementsPath,
    ]).catch((error: unknown) => {
      void appendSetupLog(`[pip install cuda] failed, speech recognition will use the CPU: ${String(error)}`);
    });
  }

  onProgress({ step: "Скачиваю языковую модель...", percent: 70 });
  await runCommand("spacy download", venvPython, ["-m", "spacy", "download", "en_core_web_sm"]);

  onProgress({ step: "Устанавливаю браузерный движок...", percent: 75 });
  await runCommand("playwright install", venvPython, ["-m", "playwright", "install", "chromium"]);

  onProgress({ step: "Скачиваю голосовую модель...", percent: 85 });
  const voicesDir = path.join(packagedDataDir(), "voices");
  await fs.mkdir(voicesDir, { recursive: true });
  const sileroPath = path.join(voicesDir, "silero_ru_v3.pt");
  const sileroAlreadyPresent = await fs
    .access(sileroPath)
    .then(() => verifyFileSha256(sileroPath, SILERO_WEIGHTS_SHA256))
    .then(() => true)
    .catch(() => false);
  if (!sileroAlreadyPresent) {
    await downloadFile(SILERO_WEIGHTS_URL, sileroPath, SILERO_WEIGHTS_SHA256, (fraction) => {
      onProgress({ step: "Скачиваю голосовую модель...", percent: 85 + Math.round(fraction * 8) });
    });
  }

  if (process.platform === "linux") {
    onProgress({ step: "Создаю ярлык в меню приложений...", percent: 95 });
    await writeLinuxDesktopEntry().catch((error: unknown) => {
      void appendSetupLog(`[desktop entry] failed: ${String(error)}`);
    });
  }

  await writeSetupState({ schemaVersion: SETUP_SCHEMA_VERSION, stockfishPath });
  await appendSetupLog(`--- setup finished ${new Date().toISOString()} ---`);
  onProgress({ step: "Готово", percent: 100 });
}

export function getSetupLogPath(): string {
  return setupLogPath();
}
