import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ConfirmDialog } from "./ConfirmDialog";

afterEach(() => {
  cleanup();
});

function buttons(): { cancel: HTMLButtonElement; confirm: HTMLButtonElement } {
  const [cancel, confirm] = screen.getAllByRole("button") as HTMLButtonElement[];
  if (!cancel || !confirm) {
    throw new Error("dialog buttons not found");
  }
  return { cancel, confirm };
}

describe("ConfirmDialog", () => {
  it("показывает заголовок, сообщение и детей, по умолчанию — danger", () => {
    render(
      <ConfirmDialog title="Выключить ПК" message="Точно?" onConfirm={vi.fn()} onCancel={vi.fn()}>
        <span>доп. поле</span>
      </ConfirmDialog>,
    );
    const dialog = screen.getByRole("alertdialog", { name: "Выключить ПК" });
    expect(dialog.getAttribute("aria-modal")).toBe("true");
    expect(dialog.className).toBe("confirm-panel");
    expect(screen.getByText("Точно?")).toBeTruthy();
    expect(screen.getByText("доп. поле")).toBeTruthy();
    expect(buttons().confirm.textContent).toBe("Подтвердить");
  });

  it("neutral-тон и своя подпись", () => {
    render(<ConfirmDialog title="Папка" message="Имя" tone="neutral" confirmLabel="Создать" onConfirm={vi.fn()} onCancel={vi.fn()} />);
    expect(screen.getByRole("alertdialog").className).toContain("confirm-panel--neutral");
    expect(buttons().confirm.textContent).toBe("Создать");
  });

  it("рисуется вне карточки, чтобы её backdrop-filter не сдвигал диалог", () => {
    const { container } = render(
      <div className="section">
        <ConfirmDialog title="T" message="M" onConfirm={vi.fn()} onCancel={vi.fn()} />
      </div>,
    );
    expect(container.querySelector(".confirm-overlay")).toBeNull();
    expect(document.body.querySelector(":scope > .confirm-overlay")).not.toBeNull();
  });

  it("кнопки и клик по фону вызывают колбэки", () => {
    const onConfirm = vi.fn();
    const onCancel = vi.fn();
    render(<ConfirmDialog title="T" message="M" onConfirm={onConfirm} onCancel={onCancel} />);
    fireEvent.click(buttons().confirm);
    fireEvent.click(buttons().cancel);
    const backdrop = document.querySelector(".confirm-overlay__backdrop");
    if (!backdrop) {
      throw new Error("backdrop not found");
    }
    fireEvent.click(backdrop);
    expect(onConfirm).toHaveBeenCalledTimes(1);
    expect(onCancel).toHaveBeenCalledTimes(2);
  });

  it("busy блокирует обе кнопки и показывает многоточие", () => {
    render(<ConfirmDialog title="T" message="M" busy onConfirm={vi.fn()} onCancel={vi.fn()} />);
    expect(buttons().cancel.disabled).toBe(true);
    expect(buttons().confirm.disabled).toBe(true);
    expect(buttons().confirm.textContent).toBe("...");
  });

  it("confirmDisabled блокирует только подтверждение", () => {
    const onConfirm = vi.fn();
    render(<ConfirmDialog title="T" message="M" confirmDisabled onConfirm={onConfirm} onCancel={vi.fn()} />);
    expect(buttons().cancel.disabled).toBe(false);
    expect(buttons().confirm.disabled).toBe(true);
    fireEvent.click(buttons().confirm);
    expect(onConfirm).not.toHaveBeenCalled();
  });
});
