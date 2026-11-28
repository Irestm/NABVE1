import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ErrorBoundary } from "./ErrorBoundary";
import { CollapsibleCard } from "./CollapsibleCard";

let shouldThrow = true;

function Flaky(): JSX.Element {
  if (shouldThrow) {
    throw new Error("панель сломалась");
  }
  return <p>панель работает</p>;
}

beforeEach(() => {
  shouldThrow = true;
  vi.spyOn(console, "error").mockImplementation(() => undefined);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("ErrorBoundary", () => {
  it("без ошибки рендерит детей", () => {
    shouldThrow = false;
    render(
      <ErrorBoundary label="Тест">
        <Flaky />
      </ErrorBoundary>,
    );
    expect(screen.getByText("панель работает")).toBeTruthy();
  });

  it("при ошибке показывает заглушку и пишет в console.error", () => {
    render(
      <ErrorBoundary label="Тест">
        <Flaky />
      </ErrorBoundary>,
    );
    expect(screen.getByRole("alert").textContent).toContain("Раздел «Тест» не загрузился");
    expect(screen.getByText("панель сломалась")).toBeTruthy();
    expect(console.error).toHaveBeenCalled();
  });

  it("«Повторить» перерисовывает детей после устранения ошибки", () => {
    render(
      <ErrorBoundary label="Тест">
        <Flaky />
      </ErrorBoundary>,
    );
    shouldThrow = false;
    fireEvent.click(screen.getByRole("button", { name: "Повторить" }));
    expect(screen.getByText("панель работает")).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("упавшая карточка не роняет соседние", () => {
    render(
      <div>
        <CollapsibleCard title="Сломанная" icon={null} accent="red" defaultOpen>
          <Flaky />
        </CollapsibleCard>
        <CollapsibleCard title="Рабочая" icon={null} accent="green" defaultOpen>
          <p>соседняя карточка</p>
        </CollapsibleCard>
      </div>,
    );
    expect(screen.getByRole("alert").textContent).toContain("Раздел «Сломанная» не загрузился");
    expect(screen.getByText("соседняя карточка")).toBeTruthy();
    expect(screen.getByRole("button", { name: /Сломанная/ })).toBeTruthy();
  });
});
