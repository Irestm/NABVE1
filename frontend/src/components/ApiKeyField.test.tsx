import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { phrase } from "../i18n";
import { ApiKeyField } from "./ApiKeyField";

afterEach(() => {
  cleanup();
});

interface Deferred {
  promise: Promise<void>;
  resolve: () => void;
  reject: (error: unknown) => void;
}

function deferred(): Deferred {
  let resolve: () => void = () => undefined;
  let reject: (error: unknown) => void = () => undefined;
  const promise = new Promise<void>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function keyInput(): HTMLInputElement {
  return screen.getByPlaceholderText("Вставьте свой API-ключ") as HTMLInputElement;
}

function saveButton(): HTMLButtonElement {
  return screen.getByRole("button", { name: /Сохранить|…/ }) as HTMLButtonElement;
}

describe("ApiKeyField", () => {
  it("показывает статус ключа и кнопку удаления только для заданного", () => {
    const { rerender } = render(
      <ApiKeyField label="Ключ" configured={false} helperText="подсказка" onSave={vi.fn()} onDelete={vi.fn()} />,
    );
    expect(screen.getByText("Ключ не задан.")).toBeTruthy();
    expect(screen.getByText("подсказка")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Удалить" })).toBeNull();
    rerender(<ApiKeyField label="Ключ" configured configuredText="Есть ключ" onSave={vi.fn()} onDelete={vi.fn()} />);
    expect(screen.getByText("Есть ключ")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Удалить" })).toBeTruthy();
  });

  it("сохраняет обрезанный ключ, блокирует форму на время и очищает поле", async () => {
    const pending = deferred();
    const onSave = vi.fn(() => pending.promise);
    render(<ApiKeyField label="Ключ" configured={false} onSave={onSave} onDelete={vi.fn()} />);
    expect(saveButton().disabled).toBe(true);
    fireEvent.change(keyInput(), { target: { value: "   " } });
    expect(saveButton().disabled).toBe(true);
    fireEvent.change(keyInput(), { target: { value: "  sk-123  " } });
    fireEvent.click(saveButton());
    expect(onSave).toHaveBeenCalledWith("sk-123");
    expect(keyInput().disabled).toBe(true);
    expect(saveButton().textContent).toBe("…");
    pending.resolve();
    await waitFor(() => expect(keyInput().value).toBe(""));
    expect(keyInput().disabled).toBe(false);
  });

  it("показывает текст ошибки сохранения и оставляет ввод", async () => {
    const onSave = vi.fn(async () => {
      throw new Error("Ключ не прошёл проверку");
    });
    render(<ApiKeyField label="Ключ" configured={false} onSave={onSave} onDelete={vi.fn()} />);
    fireEvent.change(keyInput(), { target: { value: "bad" } });
    fireEvent.click(saveButton());
    expect(await screen.findByText("Ключ не прошёл проверку")).toBeTruthy();
    expect(keyInput().value).toBe("bad");
  });

  it("для не-Error ошибок — общий текст", async () => {
    const onDelete = vi.fn(async () => {
      throw "boom";
    });
    render(<ApiKeyField label="Ключ" configured onSave={vi.fn()} onDelete={onDelete} />);
    fireEvent.click(screen.getByRole("button", { name: "Удалить" }));
    expect(await screen.findByText("Не удалось удалить ключ.")).toBeTruthy();
  });

  it("переключает видимость ключа", () => {
    render(<ApiKeyField label="Ключ" configured={false} onSave={vi.fn()} onDelete={vi.fn()} />);
    expect(keyInput().type).toBe("password");
    fireEvent.click(screen.getByRole("button", { name: "Показать ключ" }));
    expect(keyInput().type).toBe("text");
    fireEvent.click(screen.getByRole("button", { name: "Скрыть ключ" }));
    expect(keyInput().type).toBe("password");
  });

  it("раскрывает инструкцию, только если есть шаги", () => {
    const { rerender } = render(
      <ApiKeyField label="Ключ" configured={false} guideTitle="Где взять ключ" guideSteps={[]} onSave={vi.fn()} onDelete={vi.fn()} />,
    );
    expect(screen.queryByText("Где взять ключ")).toBeNull();
    rerender(
      <ApiKeyField
        label="Ключ"
        configured={false}
        guideTitle="Где взять ключ"
        guideSteps={[phrase("Вставьте ключ в поле ниже."), phrase("Скопируйте ключ и вставьте его в поле ниже.")]}
        onSave={vi.fn()}
        onDelete={vi.fn()}
      />,
    );
    fireEvent.click(screen.getByText("Где взять ключ"));
    expect(screen.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "Вставьте ключ в поле ниже.",
      "Скопируйте ключ и вставьте его в поле ниже.",
    ]);
    fireEvent.click(screen.getByText("Скрыть инструкцию"));
    expect(screen.queryByRole("listitem")).toBeNull();
  });
});
