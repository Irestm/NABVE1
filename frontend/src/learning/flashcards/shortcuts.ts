const TYPING = "input, textarea, select, [contenteditable='true']";

export function isGameShortcut(event: KeyboardEvent): boolean {
  if (event.repeat || event.altKey || event.ctrlKey || event.metaKey) {
    return false;
  }
  const typing = event.target instanceof Element && event.target.closest(TYPING) !== null;
  return !typing && document.querySelector("[aria-modal='true']") === null;
}
