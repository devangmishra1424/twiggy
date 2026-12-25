/** Values outside of React that components can follow, such as who is logged in. */

import { useSyncExternalStore } from "react";

export function store<T>(value: T) {
  const listeners = new Set<() => void>();
  const subscribe = (listener: () => void) => {
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  };
  return {
    get: () => value,
    set(next: T) {
      value = next;
      for (const tell of listeners) tell();
    },
    use: () => useSyncExternalStore(subscribe, () => value),
    /** Only what `pick` takes from it, so a change elsewhere draws nothing anew. */
    useOne: <S>(pick: (value: T) => S) => useSyncExternalStore(subscribe, () => pick(value)),
  };
}

/** The same, and this browser remembers it. */
export function kept<T extends string>(key: string, otherwise: T) {
  const value = store((recall(key) as T | null) ?? otherwise);
  return {
    ...value,
    set(next: T) {
      remember(key, next);
      value.set(next);
    },
  };
}

// Some browsers forbid their storage. Then everything lasts until a reload.
export function recall(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

export function remember(key: string, value: string | null) {
  try {
    if (value) localStorage.setItem(key, value);
    else localStorage.removeItem(key);
  } catch {
    // See above.
  }
}
