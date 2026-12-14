import { create } from "zustand";
import type { ChatMessage, PlacedOrder, Product } from "@aeroparthub/types";
import { SEED_CHAT } from "@aeroparthub/mock-data";
import { mockChatResponse } from "@aeroparthub/utils";

/* ───────────── Toasts + floating assistant visibility ───────────── */

type UiState = {
  toast: string;
  showToast: (message: string) => void;
  assistantOpen: boolean;
  assistantExpanded: boolean;
  setAssistantOpen: (open: boolean) => void;
  setAssistantExpanded: (expanded: boolean) => void;
};

let toastTimer: ReturnType<typeof setTimeout> | undefined;

export const useUiStore = create<UiState>()((set) => ({
  toast: "",
  showToast: (message) => {
    set({ toast: message });
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => set({ toast: "" }), 2800);
  },
  assistantOpen: false,
  assistantExpanded: false,
  setAssistantOpen: (assistantOpen) => set({ assistantOpen, ...(assistantOpen ? {} : { assistantExpanded: false }) }),
  setAssistantExpanded: (assistantExpanded) => set({ assistantExpanded }),
}));

/* ───────────── Assistant conversation (session only) ───────────── */

type AssistantState = {
  messages: ChatMessage[];
  send: (text: string, products: Product[]) => void;
};

export const useAssistantStore = create<AssistantState>()((set) => ({
  messages: SEED_CHAT,
  send: (text, products) => {
    const trimmed = text.trim();
    if (!trimmed) return;
    set((s) => ({ messages: [...s.messages, { role: "user", text: trimmed }, mockChatResponse(trimmed, products)] }));
  },
}));

/* ───────────── Checkout result (shown on the success page) ───────────── */

type CheckoutState = {
  placedOrder: PlacedOrder | null;
  setPlacedOrder: (order: PlacedOrder | null) => void;
};

export const useCheckoutStore = create<CheckoutState>()((set) => ({
  placedOrder: null,
  setPlacedOrder: (placedOrder) => set({ placedOrder }),
}));
