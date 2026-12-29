import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { CommandButtonDescriptor } from "../types";
import { useCommandRunner } from "./useCommandRunner";

const BASE: Omit<CommandButtonDescriptor, "name" | "label" | "dangerous"> = {
  icon: "Power",
  description: "",
  group: "power",
  params_schema: null,
};
const MUTE: CommandButtonDescriptor = { ...BASE, name: "mute", label: "Без звука", dangerous: false };
const SHUTDOWN: CommandButtonDescriptor = { ...BASE, name: "shutdown", label: "Выключить ПК", dangerous: true };

let releases: (() => void)[] = [];

function Harness(): JSX.Element {
  const { start, dialog } = useCommandRunner();
  return (
    <>
      {[MUTE, SHUTDOWN].map((command) => (
        <button key={command.name} type="button" onClick={() => start(command)}>
          {command.label}
        </button>
      ))}
      {dialog}
    </>
  );
}

beforeEach(() => {
  releases = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(
      () =>
        new Promise<Response>((resolve) => {
          releases.push(() => resolve(new Response(JSON.stringify({ status: "executed", message: "" }), { status: 200 })));
        }),
    ),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("баги запуска команд", () => {
  it("завершение прошлой команды не закрывает подтверждение новой", async () => {
    render(<Harness />);
    fireEvent.click(screen.getByRole("button", { name: "Без звука" }));
    fireEvent.click(screen.getByRole("button", { name: "Выключить ПК" }));
    expect(screen.getByRole("alertdialog")).toBeTruthy();
    await act(async () => {
      releases.forEach((release) => release());
      await new Promise((resolve) => setTimeout(resolve, 20));
    });
    expect(screen.queryByRole("alertdialog")).not.toBeNull();
  });

  it("быстрый двойной клик запускает переключатель один раз", async () => {
    render(<Harness />);
    const mute = screen.getByRole("button", { name: "Без звука" });
    fireEvent.click(mute);
    fireEvent.click(mute);
    await waitFor(() => expect(releases.length).toBeGreaterThan(0));
    expect(releases).toHaveLength(1);
  });
});
