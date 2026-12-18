import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { TuningSample, TuningState } from "../api/voiceTuning";
import { VoiceTuningSection } from "./VoiceTuningSection";

const IDLE: TuningState = { profile: { languages: {}, words: [] }, status: "idle", outcome: null, min_samples: 2 };
const GOOD: TuningSample = { heard: "открой калькулятор", correct: true, problem: null };

const api = vi.hoisted(() => ({
  getTuningState: vi.fn(),
  startTuning: vi.fn(),
  cancelTuning: vi.fn(),
  sendTuningSample: vi.fn(),
  finishTuning: vi.fn(),
  savePersonalWords: vi.fn(),
  resetTuning: vi.fn(),
}));

vi.mock("../api/voiceTuning", () => api);
vi.mock("../hooks/useOneShotRecording", () => ({
  useOneShotRecording: (onRecorded: (audio: Blob) => void) => ({
    recording: false,
    error: "",
    start: () => onRecorded(new Blob(["voice"])),
  }),
}));

async function press(name: string): Promise<void> {
  const button = await screen.findByRole("button", { name });
  await waitFor(() => expect((button as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(button);
}

describe("VoiceTuningSection", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    api.getTuningState.mockResolvedValue(IDLE);
    api.cancelTuning.mockResolvedValue(IDLE);
    api.startTuning.mockResolvedValue(["Открой калькулятор", "Заблокируй экран"]);
    api.sendTuningSample.mockResolvedValue(GOOD);
  });

  afterEach(cleanup);

  it("ведёт по фразам и показывает результат", async () => {
    api.finishTuning.mockResolvedValue({
      ...IDLE,
      status: "done",
      outcome: {
        before: 80,
        after: 95,
        use_hint: true,
        large_model: false,
        missed: [{ phrase: "Заблокируй экран", heard: "заблокирую экран" }],
      },
    });
    render(<VoiceTuningSection language="uk" />);

    await press("Начать настройку");
    expect(api.startTuning).toHaveBeenCalledWith("uk");
    await press("Записать");
    await press("Следующая фраза");
    await press("Записать");
    await press("К результату");
    await press("Подобрать настройки");

    expect(api.sendTuningSample.mock.calls.map((call) => call[0])).toEqual([0, 1]);
    expect(api.finishTuning).toHaveBeenCalledWith(false);
    expect(await screen.findByText("Верно распознано слов: 95% (было 80%)")).toBeTruthy();
    expect(screen.getByText("заблокирую экран")).toBeTruthy();
  });

  it("не засчитывает тихую запись", async () => {
    api.sendTuningSample.mockResolvedValue({ heard: "", correct: false, problem: "quiet" });
    render(<VoiceTuningSection language="ru" />);

    await press("Начать настройку");
    await press("Записать");

    expect(await screen.findByText(/Вас почти не слышно/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Следующая фраза" })).toBeNull();
    await press("Пропустить");
    await press("Пропустить");
    expect(await screen.findByText("Записано фраз: 0, нужно хотя бы 2.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Подобрать настройки" })).toBeNull();
  });

  it("удаляет записи, если настройки закрыли на полпути", async () => {
    const { unmount } = render(<VoiceTuningSection language="ru" />);

    await press("Начать настройку");
    await screen.findByText("Открой калькулятор");
    unmount();

    expect(api.cancelTuning).toHaveBeenCalledTimes(1);
  });

  it("сохраняет имена через запятую", async () => {
    api.savePersonalWords.mockResolvedValue({ ...IDLE, profile: { languages: {}, words: ["Ирина", "PyCharm"] } });
    render(<VoiceTuningSection language="ru" />);

    fireEvent.change(await screen.findByLabelText(/Имена и названия/), { target: { value: " Ирина,, PyCharm " } });
    await press("Сохранить");

    expect(await screen.findByText("Сохранено.")).toBeTruthy();
    expect(api.savePersonalWords).toHaveBeenCalledWith(["Ирина", "PyCharm"]);
  });
});
