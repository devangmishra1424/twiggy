/** Copies a text. A browser can forbid that. Then the text is selected where it stands, and this is
 * false. */
export async function copy(text: string, place: HTMLElement): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    window.getSelection()?.selectAllChildren(place);
    return false;
  }
}

export const COPY_BY_HAND =
  "Your browser doesn't allow this. The text is selected now, so you can copy it.";
