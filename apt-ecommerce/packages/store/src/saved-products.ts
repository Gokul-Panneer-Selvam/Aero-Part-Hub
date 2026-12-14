import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { ProductCard } from "@aeroparthub/types";
import { persistStorage, registerPersistedStore } from "./storage";

type SavedProductsState = {
  /** Saved products, newest first (a snapshot of the card so the list renders without another call). */
  items: ProductCard[];
  /** Returns true when the product is now saved. */
  toggle: (product: ProductCard) => boolean;
  has: (productId: string) => boolean;
  clear: () => void;
};

export const useSavedProductsStore = create<SavedProductsState>()(
  persist(
    (set, get) => ({
      items: [],
      toggle: (product) => {
        const saved = get().items.some((p) => p.id === product.id);
        set({ items: saved ? get().items.filter((p) => p.id !== product.id) : [product, ...get().items] });
        return !saved;
      },
      has: (productId) => get().items.some((p) => p.id === productId),
      clear: () => set({ items: [] }),
    }),
    { name: "aeroparthub:saved-products", storage: persistStorage(), skipHydration: true },
  ),
);
registerPersistedStore(useSavedProductsStore);
