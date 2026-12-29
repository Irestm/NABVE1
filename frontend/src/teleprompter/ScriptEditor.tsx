import { useEffect, useRef, useState } from "react";
import type { ClipboardEvent, KeyboardEvent, MouseEvent, ReactNode } from "react";
import {
  AlignCenter,
  AlignLeft,
  AlignRight,
  Bold,
  Flag,
  Italic,
  Redo2,
  RemoveFormatting,
  Strikethrough,
  Subscript,
  Superscript,
  Underline,
  Undo2,
} from "lucide-react";
import { phrase, t } from "../i18n";
import type { Phrase } from "../i18n";
import { comboLabel, comboOf } from "./keys";
import { createMarker, plainTextToHtml, sanitizeHtml } from "./richText";

interface ScriptEditorProps {
  scriptId: number;
  content: string;
  onChange: (content: string) => void;
}

interface Command {
  command: string;
  label: Phrase;
  icon: ReactNode;
}

interface MarkerDraft {
  name: string;
  key: string;
  element: HTMLElement | null;
}

const COMMANDS: Command[][] = [
  [
    { command: "undo", label: phrase("Отменить"), icon: <Undo2 size={17} /> },
    { command: "redo", label: phrase("Вернуть"), icon: <Redo2 size={17} /> },
  ],
  [
    { command: "bold", label: phrase("Жирный"), icon: <Bold size={17} /> },
    { command: "italic", label: phrase("Курсив"), icon: <Italic size={17} /> },
    { command: "underline", label: phrase("Подчёркнутый"), icon: <Underline size={17} /> },
    { command: "strikeThrough", label: phrase("Зачёркнутый"), icon: <Strikethrough size={17} /> },
    { command: "subscript", label: phrase("Нижний индекс"), icon: <Subscript size={17} /> },
    { command: "superscript", label: phrase("Верхний индекс"), icon: <Superscript size={17} /> },
  ],
  [
    { command: "justifyLeft", label: phrase("По левому краю"), icon: <AlignLeft size={17} /> },
    { command: "justifyCenter", label: phrase("По центру"), icon: <AlignCenter size={17} /> },
    { command: "justifyRight", label: phrase("По правому краю"), icon: <AlignRight size={17} /> },
  ],
];
const TEXT_COLORS = ["#ffffff", "#ffd54a", "#ff8a65", "#ff6b81", "#7ee787", "#6cc4ff", "#c3a6ff"];
const MARK_COLORS = ["#7a5c00", "#7a2e1d", "#1f5f35", "#174a78", "#4f3485"];

function ColorMenu({
  label,
  colors,
  onPick,
}: {
  label: string;
  colors: string[];
  onPick: (color: string) => void;
}): JSX.Element {
  return (
    <div className="tp-colors" role="group" aria-label={label}>
      <span className="tp-colors__label">{label}</span>
      {colors.map((color) => (
        <button
          key={color}
          type="button"
          className="tp-swatch"
          style={{ background: color }}
          aria-label={`${label} ${color}`}
          onMouseDown={(event) => event.preventDefault()}
          onClick={() => onPick(color)}
        />
      ))}
    </div>
  );
}

export function ScriptEditor({ scriptId, content, onChange }: ScriptEditorProps): JSX.Element {
  const editorRef = useRef<HTMLDivElement>(null);
  const shown = useRef<{ id: number; content: string } | null>(null);
  const savedRange = useRef<Range | null>(null);
  const [draft, setDraft] = useState<MarkerDraft | null>(null);

  useEffect(() => {
    const editor = editorRef.current;
    if (editor && (shown.current?.id !== scriptId || shown.current.content !== content)) {
      editor.innerHTML = sanitizeHtml(content);
      shown.current = { id: scriptId, content };
      savedRange.current = null;
      setDraft(null);
    }
  }, [content, scriptId]);

  function emit(): void {
    const html = sanitizeHtml(editorRef.current?.innerHTML ?? "");
    shown.current = { id: scriptId, content: html };
    onChange(html);
  }

  function apply(command: string, value?: string): void {
    editorRef.current?.focus();
    document.execCommand("styleWithCSS", false, String(command === "foreColor" || command === "hiliteColor"));
    document.execCommand(command, false, value);
    emit();
  }

  function onPaste(event: ClipboardEvent<HTMLDivElement>): void {
    event.preventDefault();
    const html = event.clipboardData.getData("text/html");
    const text = event.clipboardData.getData("text/plain");
    if (html) {
      document.execCommand("insertHTML", false, sanitizeHtml(html, { keepColors: false }));
    } else if (text.includes("\n")) {
      document.execCommand("insertHTML", false, plainTextToHtml(text));
    } else {
      document.execCommand("insertText", false, text);
    }
    emit();
  }

  function startMarker(): void {
    const selection = window.getSelection();
    const editor = editorRef.current;
    const range = selection && selection.rangeCount > 0 ? selection.getRangeAt(0) : null;
    savedRange.current = range && editor?.contains(range.commonAncestorContainer) ? range.cloneRange() : null;
    setDraft({ name: savedRange.current?.toString().trim().slice(0, 40) ?? "", key: "", element: null });
  }

  function saveMarker(): void {
    const editor = editorRef.current;
    if (!draft || !editor) {
      return;
    }
    const marker = createMarker(draft);
    if (draft.element) {
      draft.element.replaceWith(marker);
    } else if (savedRange.current) {
      savedRange.current.collapse(true);
      savedRange.current.insertNode(marker);
    } else {
      editor.prepend(marker);
    }
    setDraft(null);
    emit();
  }

  function removeMarker(): void {
    draft?.element?.remove();
    setDraft(null);
    emit();
  }

  function onClick(event: MouseEvent<HTMLDivElement>): void {
    const element = event.target instanceof HTMLElement ? event.target.closest<HTMLElement>("[data-marker]") : null;
    if (element) {
      setDraft({ name: element.dataset.marker ?? "", key: element.dataset.key ?? "", element });
    }
  }

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>): void {
    if ((event.ctrlKey || event.metaKey) && event.code === "KeyM") {
      event.preventDefault();
      startMarker();
    }
  }

  return (
    <div className="tp-editor">
      <div className="tp-toolbar" role="toolbar" aria-label={t("Оформление текста")}>
        {COMMANDS.map((group, index) => (
          <div key={index} className="tp-toolbar__group">
            {group.map(({ command, label, icon }) => (
              <button
                key={command}
                type="button"
                className="tp-tool"
                title={t(label)}
                aria-label={t(label)}
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => apply(command)}
              >
                {icon}
              </button>
            ))}
          </div>
        ))}
        <ColorMenu label={t("Цвет")} colors={TEXT_COLORS} onPick={(color) => apply("foreColor", color)} />
        <ColorMenu label={t("Фон")} colors={MARK_COLORS} onPick={(color) => apply("hiliteColor", color)} />
        <div className="tp-toolbar__group">
          <button
            type="button"
            className="tp-tool"
            title={t("Убрать оформление")}
            aria-label={t("Убрать оформление")}
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => apply("removeFormat")}
          >
            <RemoveFormatting size={17} />
          </button>
          <button
            type="button"
            className="tp-tool tp-tool--wide"
            title="Ctrl + M"
            onMouseDown={(event) => event.preventDefault()}
            onClick={startMarker}
          >
            <Flag size={16} />
            {t("Метка")}
          </button>
        </div>
      </div>

      {draft && (
        <form
          className="tp-marker-form"
          onSubmit={(event) => {
            event.preventDefault();
            saveMarker();
          }}
        >
          <input
            value={draft.name}
            autoFocus
            maxLength={80}
            placeholder={t("Название метки")}
            aria-label={t("Название метки")}
            onChange={(event) => setDraft({ ...draft, name: event.target.value })}
          />
          <input
            className="tp-marker-form__key"
            value={draft.key ? comboLabel(draft.key) : ""}
            readOnly
            placeholder={t("Клавиша перехода")}
            aria-label={t("Клавиша перехода")}
            onKeyDown={(event) => {
              const combo = comboOf(event.nativeEvent);
              if (combo && combo !== "Tab" && combo !== "Enter" && combo !== "Escape") {
                event.preventDefault();
                setDraft({ ...draft, key: combo === "Backspace" ? "" : combo });
              }
            }}
          />
          <button type="submit">{t("Готово")}</button>
          {draft.element && (
            <button type="button" className="button--secondary" onClick={removeMarker}>
              {t("Удалить")}
            </button>
          )}
          <button type="button" className="button--secondary" onClick={() => setDraft(null)}>
            {t("Отмена")}
          </button>
        </form>
      )}

      <div
        ref={editorRef}
        className="tp-editor__text"
        contentEditable
        suppressContentEditableWarning
        role="textbox"
        aria-multiline="true"
        aria-label={t("Текст для суфлёра")}
        data-placeholder={t("Напишите или вставьте текст…")}
        spellCheck={false}
        onInput={emit}
        onPaste={onPaste}
        onClick={onClick}
        onKeyDown={onKeyDown}
      />
    </div>
  );
}
