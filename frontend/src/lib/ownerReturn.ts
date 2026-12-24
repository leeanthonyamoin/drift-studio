/**
 * The owner screen this tab was last on, so the site can offer a way back to it.
 * Kept per tab: a visitor who never opened /owner here never has one.
 */
const KEY = "drift-owner-return";

export const ownerReturn = {
  get: (): string | null => sessionStorage.getItem(KEY),
  set: (path: string): void => sessionStorage.setItem(KEY, path),
  clear: (): void => sessionStorage.removeItem(KEY),
};
