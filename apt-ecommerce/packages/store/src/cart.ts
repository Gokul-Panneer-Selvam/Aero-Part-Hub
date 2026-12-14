import { create } from "zustand";
import { persist } from "zustand/middleware";
import { SEED_CART } from "@aeroparthub/mock-data";
import { VALID_COUPONS } from "@aeroparthub/utils";
import { persistStorage, registerPersistedStore } from "./storage";

type CartState = {
  /** productId → quantity */
  items: Record<number, number>;
  couponApplied: boolean;
  add: (productId: number, quantity?: number) => void;
  /** Returns the stock cap when the requested quantity was clamped. */
  adjust: (productId: number, delta: number, stock?: number) => { cappedAt?: number };
  remove: (productId: number) => void;
  clear: () => void;
  applyCoupon: (code: string) => boolean;
};

export const useCartStore = create<CartState>()(
  persist(
    (set, get) => ({
      items: { ...SEED_CART },
      couponApplied: false,
      add: (productId, quantity = 1) =>
        set((s) => ({ items: { ...s.items, [productId]: (s.items[productId] ?? 0) + quantity } })),
      adjust: (productId, delta, stock) => {
        const quantity = (get().items[productId] ?? 0) + delta;
        const next = { ...get().items };
        let cappedAt: number | undefined;
        if (quantity <= 0) delete next[productId];
        else if (stock !== undefined && stock > 0 && quantity > stock) {
          next[productId] = stock;
          cappedAt = stock;
        } else next[productId] = quantity;
        set({ items: next });
        return { cappedAt };
      },
      remove: (productId) =>
        set((s) => {
          const next = { ...s.items };
          delete next[productId];
          return { items: next };
        }),
      clear: () => set({ items: {}, couponApplied: false }),
      applyCoupon: (code) => {
        const valid = VALID_COUPONS.includes(code.trim().toUpperCase());
        if (valid) set({ couponApplied: true });
        return valid;
      },
    }),
    { name: "aeroparthub:cart", storage: persistStorage(), skipHydration: true },
  ),
);
registerPersistedStore(useCartStore);

export const selectCartCount = (s: CartState) => Object.values(s.items).reduce((sum, n) => sum + n, 0);
