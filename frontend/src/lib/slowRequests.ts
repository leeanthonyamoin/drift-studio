import { useSyncExternalStore } from "react";

// The free backend host sleeps when idle and takes about a minute to wake.
// Requests that take longer than this turn the "waking up" notice on.
export const SLOW_AFTER_MS = 4000;

let slow = 0;
const listeners = new Set<() => void>();

function change(by: number): void {
  slow += by;
  listeners.forEach((l) => l());
}

/** Watch a request, counting it as slow from SLOW_AFTER_MS until it ends. */
export async function watch<T>(work: Promise<T>): Promise<T> {
  let counted = false;
  const timer = setTimeout(() => {
    counted = true;
    change(1);
  }, SLOW_AFTER_MS);
  try {
    return await work;
  } finally {
    clearTimeout(timer);
    if (counted) change(-1);
  }
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** True while any request is slow. */
export function useSlowRequests(): boolean {
  return useSyncExternalStore(subscribe, () => slow > 0);
}
