import { useEffect, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { Copy } from "lucide-react";
import { addTerms, createSet, getSetPrompt, importSets, mergeSets, previewMerge } from "../../api/flashcards";
import type { AddResult, ImportedSet, MergePreview, SetSummary } from "../../api/flashcards";
import { t } from "../../i18n";
import { Dialog } from "./Dialog";
import { VoiceLanguageSelect } from "./VoiceLanguageSelect";
import { useMounted } from "../../hooks/useMounted";
import { useTask } from "../../hooks/useTask";

const SHOWN_BAD_LINES = 15;

function TermsField({ value, onChange }: { value: string; onChange: (value: string) => void }): JSX.Element {
  return (
    <label className="ql-field">
      <span className="ql-field__label">{t("Слова")}</span>
      <textarea
        className="ql-input"
        value={value}
        rows={8}
        placeholder={"apple - яблоко\nbank - банк / берег реки"}
        onChange={(event) => onChange(event.target.value)}
      />
      <span className="ql-muted">
        {t("Каждая пара с новой строки: слово - перевод. Подходит и экспорт из Quizlet.")}
      </span>
    </label>
  );
}

function AddedSummary({ result }: { result: AddResult }): JSX.Element {
  return (
    <div className="ql-field" role="status">
      <p>{t("Добавлено слов: {count}", { count: result.added })}</p>
      {result.skipped > 0 && (
        <p className="ql-muted">{t("Пропущено повторов или сверх лимита: {count}", { count: result.skipped })}</p>
      )}
      {result.bad_lines.length > 0 && (
        <p className="ql-muted">
          {t("Строки без разделителя: {lines}", { lines: result.bad_lines.slice(0, SHOWN_BAD_LINES).join(", ") })}
        </p>
      )}
    </div>
  );
}

interface FormDialogProps {
  title: string;
  submitLabel: string;
  disabled: boolean;
  busy: boolean;
  error: string;
  onSubmit: () => void;
  onClose: () => void;
  children: ReactNode;
}

function FormDialog({
  title,
  submitLabel,
  disabled,
  busy,
  error,
  onSubmit,
  onClose,
  children,
}: FormDialogProps): JSX.Element {
  function submit(event: FormEvent): void {
    event.preventDefault();
    onSubmit();
  }
  return (
    <Dialog title={title} onClose={onClose}>
      <form className="ql-form" onSubmit={submit}>
        {children}
        {error && (
          <p className="ql-error" role="alert">
            {error}
          </p>
        )}
        <div className="ql-dialog__buttons">
          <button type="button" className="ql-button" onClick={onClose}>
            {t("Отмена")}
          </button>
          <button type="submit" className="ql-button ql-button--primary" disabled={disabled || busy}>
            {submitLabel}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function DoneDialog({
  title,
  onDone,
  children,
}: {
  title: string;
  onDone: () => void;
  children: ReactNode;
}): JSX.Element {
  return (
    <Dialog title={title} onClose={onDone}>
      {children}
      <div className="ql-dialog__buttons">
        <button type="button" className="ql-button ql-button--primary" onClick={onDone} autoFocus>
          {t("Готово")}
        </button>
      </div>
    </Dialog>
  );
}

interface CreateSetDialogProps {
  languages: string[];
  onClose: () => void;
  onCreated: (setId: number) => void;
  onChanged: () => void;
}

export function CreateSetDialog({ languages, onClose, onCreated, onChanged }: CreateSetDialogProps): JSX.Element {
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [lang, setLang] = useState<string | null>(null);
  const [result, setResult] = useState<AddResult | null>(null);
  const mounted = useMounted();
  const { busy, error, run } = useTask();

  function submit(): void {
    void run(async () => {
      const created = await createSet(title, text, lang);
      if (!mounted.current) {
        onChanged();
      } else if (created.skipped > 0 || created.bad_lines.length > 0) {
        setResult(created);
      } else {
        onCreated(created.set_id);
      }
    });
  }

  if (result) {
    return (
      <DoneDialog title={t("Набор создан")} onDone={() => onCreated(result.set_id)}>
        <AddedSummary result={result} />
      </DoneDialog>
    );
  }
  return (
    <FormDialog
      title={t("Новый набор")}
      submitLabel={t("Создать")}
      disabled={!title.trim() || !text.trim()}
      busy={busy}
      error={error}
      onSubmit={submit}
      onClose={onClose}
    >
      <label className="ql-field">
        <span className="ql-field__label">{t("Название")}</span>
        <input className="ql-input" value={title} autoFocus onChange={(event) => setTitle(event.target.value)} />
      </label>
      <TermsField value={text} onChange={setText} />
      <VoiceLanguageSelect value={lang} languages={languages} onChange={setLang} />
    </FormDialog>
  );
}

interface AddTermsDialogProps {
  setId: number;
  onClose: () => void;
  onAdded: () => void;
  onChanged: () => void;
}

export function AddTermsDialog({ setId, onClose, onAdded, onChanged }: AddTermsDialogProps): JSX.Element {
  const [text, setText] = useState("");
  const [result, setResult] = useState<AddResult | null>(null);
  const mounted = useMounted();
  const { busy, error, run } = useTask();

  function submit(): void {
    void run(async () => {
      const added = await addTerms(setId, text);
      if (mounted.current) {
        setResult(added);
      } else {
        onChanged();
      }
    });
  }

  if (result) {
    return (
      <DoneDialog title={t("Добавить слова")} onDone={onAdded}>
        <AddedSummary result={result} />
      </DoneDialog>
    );
  }
  return (
    <FormDialog
      title={t("Добавить слова")}
      submitLabel={t("Добавить")}
      disabled={!text.trim()}
      busy={busy}
      error={error}
      onSubmit={submit}
      onClose={onClose}
    >
      <TermsField value={text} onChange={setText} />
    </FormDialog>
  );
}

function importedLine(item: ImportedSet): string {
  if (item.status === "limit") {
    return t("«{title}» — достигнут лимит наборов", { title: item.title });
  }
  return item.status === "created"
    ? t("«{title}» — создан, слов: {count}", { title: item.title, count: item.added })
    : t("«{title}» — дополнен, новых слов: {count}", { title: item.title, count: item.added });
}

interface ImportDialogProps {
  onClose: () => void;
  onImported: () => void;
  onChanged: () => void;
}

export function ImportDialog({ onClose, onImported, onChanged }: ImportDialogProps): JSX.Element {
  const [text, setText] = useState("");
  const [copied, setCopied] = useState(false);
  const [imported, setImported] = useState<ImportedSet[] | null>(null);
  const mounted = useMounted();
  const { busy, error, run } = useTask();

  function submit(): void {
    void run(async () => {
      const sets = await importSets(text);
      if (mounted.current) {
        setImported(sets);
      } else {
        onChanged();
      }
    });
  }

  function copyPrompt(): void {
    void run(async () => {
      await navigator.clipboard.writeText(await getSetPrompt());
      setCopied(true);
    });
  }

  if (imported) {
    return (
      <DoneDialog title={t("Импорт из Claude")} onDone={onImported}>
        <ul className="ql-plain-list" role="status">
          {imported.map((item, index) => (
            <li key={index}>
              {importedLine(item)}
              {item.skipped > 0 && (
                <span className="ql-muted ql-block">
                  {t("Пропущено повторов или сверх лимита: {count}", { count: item.skipped })}
                </span>
              )}
              {item.bad_lines > 0 && (
                <span className="ql-muted ql-block">{t("Строк без пары: {count}", { count: item.bad_lines })}</span>
              )}
            </li>
          ))}
        </ul>
      </DoneDialog>
    );
  }
  return (
    <FormDialog
      title={t("Импорт из Claude")}
      submitLabel={t("Импортировать")}
      disabled={!text.trim()}
      busy={busy}
      error={error}
      onSubmit={submit}
      onClose={onClose}
    >
      <ol className="ql-steps">
        <li>
          {t("Скопируйте промт и вставьте его в свой чат с Claude.")}
          <button type="button" className="ql-button ql-button--small" onClick={copyPrompt}>
            <Copy size={16} />
            {copied ? t("Скопировано") : t("Скопировать промт")}
          </button>
        </li>
        <li>{t("Добавьте туда фото, текст, транскрипт или название фильма.")}</li>
        <li>{t("Ответ Claude целиком вставьте сюда. Набор с тем же названием дополнится без повторов.")}</li>
      </ol>
      <label className="ql-field">
        <span className="ql-field__label">{t("Ответ Claude")}</span>
        <textarea
          className="ql-input"
          value={text}
          rows={8}
          onChange={(event) => setText(event.target.value)}
        />
      </label>
    </FormDialog>
  );
}

interface MergeDialogProps {
  sets: SetSummary[];
  onClose: () => void;
  onMerged: (setId: number) => void;
  onChanged: () => void;
}

export function MergeDialog({ sets, onClose, onMerged, onChanged }: MergeDialogProps): JSX.Element {
  const [picked, setPicked] = useState<number[]>([]);
  const [preview, setPreview] = useState<MergePreview | null>(null);
  const [title, setTitle] = useState("");
  const mounted = useMounted();
  const { busy, error, run } = useTask();

  function merge(): void {
    void run(async () => {
      const mergedId = await mergeSets(picked, title);
      if (mounted.current) {
        onMerged(mergedId);
      } else {
        onChanged();
      }
    });
  }

  useEffect(() => {
    if (preview) {
      setTitle(preview.title);
    }
  }, [preview]);

  function toggle(setId: number): void {
    setPicked((previous) => (previous.includes(setId) ? previous.filter((id) => id !== setId) : [...previous, setId]));
  }

  if (preview) {
    return (
      <FormDialog
        title={t("Объединить наборы")}
        submitLabel={t("Объединить")}
        disabled={!title.trim()}
        busy={busy}
        error={error}
        onSubmit={merge}
        onClose={onClose}
      >
        <label className="ql-field">
          <span className="ql-field__label">{t("Название")}</span>
          <input className="ql-input" value={title} autoFocus onChange={(event) => setTitle(event.target.value)} />
        </label>
        <p>{t("Слов в новом наборе: {count}", { count: preview.total })}</p>
        <p className="ql-muted">{t("Выбранные наборы исчезнут, их слова и прогресс перейдут в новый.")}</p>
      </FormDialog>
    );
  }
  return (
    <FormDialog
      title={t("Объединить наборы")}
      submitLabel={t("Далее")}
      disabled={picked.length < 2}
      busy={busy}
      error={error}
      onSubmit={() => void run(async () => setPreview(await previewMerge(picked)))}
      onClose={onClose}
    >
      <p className="ql-muted">{t("Отметьте хотя бы два набора.")}</p>
      <div className="ql-check-list">
        {sets.map((item) => (
          <label key={item.id} className="ql-check">
            <input type="checkbox" checked={picked.includes(item.id)} onChange={() => toggle(item.id)} />
            <span>{item.title}</span>
            <span className="ql-muted">{item.total}</span>
          </label>
        ))}
      </div>
    </FormDialog>
  );
}
