import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { PrompterMessage } from "./desktop";
import { PrompterWindow } from "./PrompterWindow";
import { TEST_SETTINGS, installDesktop, json, stubTeleprompterServer, stubTextLayout, testScript } from "./testSupport";
import type { ServerCall, TestDesktop } from "./testSupport";

const SCRIPT = testScript(1, "Речь", "<div>Добрый вечер</div>");
const FRAME: PrompterMessage = {
  type: "frame",
  scriptId: 1,
  offset: 120,
  size: { width: 800, height: 600 },
  status: { playing: false, direction: 1, countdown: 2, elapsed: 0, remaining: 5, percent: 10 },
};

let desktop: TestDesktop;
let calls: ServerCall[] = [];

beforeEach(() => {
  desktop = installDesktop();
  calls = stubTeleprompterServer([SCRIPT]);
  stubTextLayout(100000);
  vi.spyOn(console, "error").mockImplementation(() => undefined);
});

afterEach(() => {
  cleanup();
  delete window.assistantAPI;
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function sent(): PrompterMessage[] {
  return vi.mocked(desktop.api.send).mock.calls.map(([message]) => message);
}

function lastFrame(): Extract<PrompterMessage, { type: "frame" }> | undefined {
  return sent().filter((message) => message.type === "frame").at(-1);
}

describe("главное окно суфлёра", () => {
  it("слушается пульта: пуск, в начало, закрыть", async () => {
    render(<PrompterWindow scriptId={1} copy={false} mirror={false} />);
    await screen.findByRole("toolbar", { name: "Управление суфлёром" });
    act(() => desktop.emit({ type: "command", command: "toggle" }));
    await waitFor(() => expect(lastFrame()?.offset).toBeGreaterThan(0));
    expect(lastFrame()?.status.playing).toBe(true);
    act(() => desktop.emit({ type: "command", command: "restart" }));
    expect(lastFrame()).toMatchObject({ offset: 0, status: { playing: false } });
    act(() => desktop.emit({ type: "command", command: "close" }));
    await waitFor(() => expect(desktop.api.close).toHaveBeenCalledTimes(1));
  });

  it("перед закрытием сохраняет изменённые настройки", async () => {
    render(<PrompterWindow scriptId={1} copy={false} mirror={false} />);
    fireEvent.click(await screen.findByRole("button", { name: "Быстрее" }));
    expect(sent()).toContainEqual({ type: "settings", settings: { ...TEST_SETTINGS, velocity: 4 } });
    fireEvent.keyDown(window, { code: "Escape" });
    await waitFor(() => expect(desktop.api.close).toHaveBeenCalledTimes(1));
    expect(calls.filter((call) => call.method === "PUT").map((call) => call.body?.velocity)).toEqual([4]);
  });

  it("показывает свежий текст из редактора и не берёт чужой", async () => {
    render(<PrompterWindow scriptId={1} copy={false} mirror={false} />);
    await screen.findByText("Добрый вечер");
    act(() => desktop.emit({ type: "script", script: { ...SCRIPT, id: 2, content: "<div>чужой</div>" } }));
    expect(screen.queryByText("чужой")).toBeNull();
    act(() => desktop.emit({ type: "script", script: { ...SCRIPT, content: "<div>правка</div>" } }));
    expect(screen.getByText("правка")).toBeTruthy();
  });

  it("кнопки окна управляют размером и полным экраном", async () => {
    render(<PrompterWindow scriptId={1} copy={false} mirror={false} />);
    fireEvent.click(await screen.findByRole("button", { name: "Во весь экран" }));
    expect(desktop.api.toggleFullscreen).toHaveBeenCalledTimes(1);
    fireEvent.pointerMove(screen.getByRole("button", { name: "Размер окна" }), { buttons: 1, clientX: 388, clientY: 288 });
    expect(desktop.api.resize).toHaveBeenCalledWith({ width: 400, height: 300 });
  });

  it("если текст удалён, предлагает закрыть окно", async () => {
    render(<PrompterWindow scriptId={404} copy={false} mirror={false} />);
    expect((await screen.findByRole("alert")).textContent).toContain("нет такого");
    fireEvent.click(screen.getByRole("button", { name: "Закрыть" }));
    expect(desktop.api.close).toHaveBeenCalledTimes(1);
  });

  it("при закрытии снимает подписки", async () => {
    const { unmount } = render(<PrompterWindow scriptId={1} copy={false} mirror={false} />);
    await screen.findByText("Добрый вечер");
    expect(document.documentElement.classList.contains("tp-window")).toBe(true);
    unmount();
    expect(desktop.listenerCount()).toBe(0);
    expect(document.documentElement.classList.contains("tp-window")).toBe(false);
  });
});

describe("копия на другом экране", () => {
  it("ждёт первый кадр, повторяет место и отсчёт, зеркалит по своей настройке", async () => {
    const { container } = render(<PrompterWindow scriptId={1} copy mirror />);
    await waitFor(() => expect(calls).toHaveLength(2));
    await act(async () => Promise.resolve());
    expect(container.innerHTML).toBe("");
    act(() => desktop.emit(FRAME));
    await screen.findByText("Добрый вечер");
    expect(screen.getByRole("timer").textContent).toBe("2");
    expect((container.querySelector(".tp-stage") as HTMLElement).style.transform).toBe("scale(-1, 1)");
    expect((container.querySelector(".tp-stage__track") as HTMLElement).style.transform).toBe("translate3d(0, -120px, 0)");
    expect(sent()).toEqual([]);
  });

  it("Esc на копии просит закрыть весь показ", async () => {
    render(<PrompterWindow scriptId={1} copy mirror={false} />);
    fireEvent.keyDown(window, { key: "a" });
    expect(sent()).toEqual([]);
    fireEvent.keyDown(window, { key: "Escape" });
    expect(sent()).toEqual([{ type: "command", command: "close" }]);
  });

  it("принимает новые настройки и не сохраняет их сама", async () => {
    const { container } = render(<PrompterWindow scriptId={1} copy mirror={false} />);
    await waitFor(() => expect(calls).toHaveLength(2));
    act(() => desktop.emit(FRAME));
    await screen.findByText("Добрый вечер");
    act(() => desktop.emit({ type: "settings", settings: { ...TEST_SETTINGS, mirror_vertical: true } }));
    expect((container.querySelector(".tp-stage") as HTMLElement).style.transform).toBe("scale(1, -1)");
    expect(calls.some((call) => call.method === "PUT")).toBe(false);
  });
});

describe("запуск окна при сбое", () => {
  it("ошибка настроек видна сразу", async () => {
    stubTeleprompterServer([SCRIPT], (call) => (call.path === "/settings" ? json({ detail: "нет связи" }, 500) : undefined));
    render(<PrompterWindow scriptId={1} copy={false} mirror={false} />);
    expect((await screen.findByRole("alert")).textContent).toContain("нет связи");
  });
});
