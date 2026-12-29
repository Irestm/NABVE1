import { act, cleanup, fireEvent, render, renderHook, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useCommandRunner } from "./useCommandRunner";
import { useCustomCommandRunner } from "./useCustomCommandRunner";
import type { CommandButtonDescriptor, CommandParamField } from "../types";

let sent: Record<string, unknown>[] = [];
let reply: (command: string) => Promise<Response>;

function field(name: string, overrides: Partial<CommandParamField> = {}): CommandParamField {
  return { name, type: "text", label: name, min: null, max: null, options: null, optional: false, ...overrides };
}

function command(name: string, schema: CommandParamField[] | null = null): CommandButtonDescriptor {
  return { name, label: name, icon: "Power", description: "", group: "power", dangerous: false, params_schema: schema };
}

function answer(body: Record<string, unknown>): Response {
  return new Response(JSON.stringify({ status: "executed", message: "", token: null, result: null, ...body }));
}

function Harness({ item }: { item: CommandButtonDescriptor }): JSX.Element {
  const { start, dialog, resultMessage, resultError } = useCommandRunner();
  return (
    <>
      <button type="button" onClick={() => start(item)}>
        запуск
      </button>
      <output>{resultError ? `сбой: ${resultError}` : resultMessage}</output>
      {dialog}
    </>
  );
}

beforeEach(() => {
  sent = [];
  reply = async () => answer({});
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (_input: RequestInfo | URL, init?: RequestInit) => {
      const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
      sent.push(body);
      return reply(String(body.command));
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("запуск системных команд", () => {
  it.each([
    [{ percent: 41.6 }, "42"],
    [{ percent: 400 }, "100"],
    [{ percent: "нет" }, "0"],
  ])("громкость %j открывает ползунок на %s", async (result, expected) => {
    reply = async () => answer({ result });
    render(<Harness item={command("set_volume", [field("percent", { type: "number", min: 0, max: 100 })])} />);
    fireEvent.click(screen.getByRole("button", { name: "запуск" }));
    expect(((await screen.findByRole("slider")) as HTMLInputElement).value).toBe(expected);
  });

  it("если громкость не читается, окно всё равно открывается", async () => {
    reply = async () => Promise.reject(new TypeError("нет связи"));
    render(<Harness item={command("set_volume", [field("percent", { type: "number", min: 0, max: 100 })])} />);
    fireEvent.click(screen.getByRole("button", { name: "запуск" }));
    expect(((await screen.findByRole("slider")) as HTMLInputElement).value).toBe("0");
  });

  it("пустое обязательное поле не даёт запустить, пустое необязательное не отправляется", async () => {
    render(<Harness item={command("open", [field("город"), field("заметка", { optional: true }), field("число", { type: "number" })])} />);
    fireEvent.click(screen.getByRole("button", { name: "запуск" }));
    const dialog = screen.getByRole("alertdialog");
    const confirm = within(dialog).getByRole("button", { name: "Выполнить" }) as HTMLButtonElement;
    fireEvent.change(within(dialog).getByLabelText("город"), { target: { value: "  " } });
    expect(confirm.disabled).toBe(true);
    fireEvent.change(within(dialog).getByLabelText("город"), { target: { value: "Киев" } });
    fireEvent.click(confirm);
    await waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0]?.params).toEqual({ город: "Киев", число: 0 });
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
  });

  it("обрыв связи закрывает окно и показывает сбой", async () => {
    reply = async () => Promise.reject(new TypeError("нет связи"));
    render(<Harness item={command("mute")} />);
    fireEvent.click(screen.getByRole("button", { name: "запуск" }));
    expect(await screen.findByText("сбой: Не удалось выполнить «mute».")).toBeTruthy();
  });
});

describe("запуск своих команд", () => {
  it("двойной запуск уходит одним запросом, clear убирает итог", async () => {
    const { result } = renderHook(() => useCustomCommandRunner());
    await act(async () => {
      result.current.start("mail", "почта");
      result.current.start("mail", "почта");
    });
    expect(sent).toHaveLength(1);
    expect(result.current.message).toBe("Команда «почта» выполнена.");
    act(() => result.current.clear());
    expect(result.current).toMatchObject({ message: "", error: "", dialog: null });
  });
});
