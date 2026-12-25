import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { HelpCenter } from "./HelpCenter";

afterEach(() => {
  cleanup();
});

describe("HelpCenter", () => {
  it("открывается кнопкой и закрывается крестиком и Esc", () => {
    render(<HelpCenter />);
    expect(screen.queryByRole("dialog")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Как пользоваться" }));
    const dialog = screen.getByRole("dialog", { name: "Как пользоваться" });
    expect(within(dialog).getByText("Голосом")).toBeTruthy();
    expect(within(dialog).getByText("Провайдеры ИИ")).toBeTruthy();

    fireEvent.click(within(dialog).getByRole("button", { name: "Закрыть" }));
    expect(screen.queryByRole("dialog")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Как пользоваться" }));
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
