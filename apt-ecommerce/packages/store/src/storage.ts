import { createJSONStorage, type PersistStorage } from "zustand/middleware";

/** Minimal key-value contract satisfied by `localStorage` (web) and AsyncStorage (native). */
export interface KeyValueStorage {
  getItem(key: string): string | null | Promise<string | null>;
  setItem(key: string, value: string): void | Promise<void>;
  removeItem(key: string): void | Promise<void>;
}

let impl: KeyValueStorage | null = null;

/** Call once at app start with the platform storage. Stores read through this lazily. */
export function configureStoreStorage(storage: KeyValueStorage) {
  impl = storage;
}

const lazy: KeyValueStorage = {
  getItem: (key) => impl?.getItem(key) ?? null,
  setItem: (key, value) => impl?.setItem(key, value),
  removeItem: (key) => impl?.removeItem(key),
};

export function persistStorage<T>(): PersistStorage<T> | undefined {
  return createJSONStorage<T>(() => lazy);
}

type Rehydratable = { persist: { rehydrate: () => Promise<void> | void } };
const registry: Rehydratable[] = [];
export function registerPersistedStore(store: Rehydratable) {
  registry.push(store);
}

/**
 * Persisted stores use `skipHydration` so server-rendered HTML always matches the first client render.
 * Call this once after mount (see web `Providers`, mobile root layout).
 */
export async function rehydrateStores() {
  await Promise.all(registry.map((store) => store.persist.rehydrate()));
}
