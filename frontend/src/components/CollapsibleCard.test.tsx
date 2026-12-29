import { StrictMode } from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CollapsibleCard } from "./CollapsibleCard";

const onAction = vi.fn();

function card(signal?: number, open = false): JSX.Element {
  return (
    <StrictMode>
      <CollapsibleCard
        title="Карточка"
        icon={null}
        color="#fff"
        defaultOpen={open}
        {...(signal === undefined ? {} : { openSignal: signal })}
        action={
          <button type="button" onClick={onAction}>
            закрепить
          </button>
        }
      >
        текст
      </CollapsibleCard>
    </StrictMode>
  );
}

function header(): HTMLElement {
  return screen.getByRole("button", { name: /Карточка/ });
}

function isOpen(): boolean {
  return header().getAttribute("aria-expanded") === "true";
}

afterEach(cleanup);

describe("сворачиваемая карточка", () => {
  it("сигнал раскрывает только при изменении и не мешает свернуть снова", () => {
    const { rerender } = render(card(0));
    expect(isOpen()).toBe(false);
    rerender(card(1));
    expect(isOpen()).toBe(true);
    fireEvent.click(header());
    rerender(card(1));
    expect(isOpen()).toBe(false);
    rerender(card(2));
    expect(isOpen()).toBe(true);
  });

  it("кнопка в шапке не сворачивает карточку", () => {
    render(card(undefined, true));
    fireEvent.click(screen.getByRole("button", { name: "закрепить" }));
    expect(onAction).toHaveBeenCalledTimes(1);
    expect(isOpen()).toBe(true);
  });
});
