import { create } from "zustand";
import { persist } from "zustand/middleware";
import { SEED_WISHLIST } from "@aeroparthub/mock-data";
import { persistStorage, registerPersistedStore } from "./storage";

type WishlistState = {
  ids: number[];
  /** Returns true when the product is now saved. */
  toggle: (productId: number) => boolean;
};

export const useWishlistStore = create<WishlistState>()(
  persist(
    (set, get) => ({
      ids: [...SEED_WISHLIST],
      toggle: (productId) => {
        const saved = get().ids.includes(productId);
        set({ ids: saved ? get().ids.filter((id) => id !== productId) : [...get().ids, productId] });
        return !saved;
      },
    }),
    { name: "aeroparthub:wishlist", storage: persistStorage(), skipHydration: true },
  ),
);
registerPersistedStore(useWishlistStore);
