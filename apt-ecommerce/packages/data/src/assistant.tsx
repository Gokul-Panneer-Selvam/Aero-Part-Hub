import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ProductCard } from "@aeroparthub/types";
import { useApi } from "./index";

export type ChatLine = { id: string; role: "user" | "assistant" | "system"; text: string; products: ProductCard[] };
type Chat = { id: string; status: string; lines: ChatLine[] };

const KEY = ["assistant", "conversation"] as const;
const toLine = (m: { id: string; role: string; text: string; products: unknown[] }): ChatLine => ({
  id: m.id, role: m.role === "user" ? "user" : m.role === "assistant" || m.role === "bot" ? "assistant" : "system", text: m.text, products: m.products as ProductCard[],
});

/** One shared conversation with the product guide, kept in the query cache so the floating widget and the full page show the same chat. */
export function useAssistantChat() {
  const { shop } = useApi();
  const qc = useQueryClient();
  const chat = useQuery({
    queryKey: KEY,
    staleTime: Infinity,
    gcTime: Infinity,
    retry: false,
    queryFn: async (): Promise<Chat> => {
      const c = await shop.startConversation();
      return { id: c.id, status: c.status, lines: c.messages.map(toLine) };
    },
  });
  const append = (lines: ChatLine[], status?: string) =>
    qc.setQueryData<Chat>(KEY, (cur) => (cur ? { ...cur, status: status ?? cur.status, lines: [...cur.lines, ...lines] } : cur));

  const send = useMutation({
    mutationFn: async (text: string) => {
      const id = chat.data?.id;
      if (!id) throw new Error("The product guide is not available right now.");
      append([{ id: `local-${Date.now()}`, role: "user", text, products: [] }]);
      return shop.sendMessage(id, text);
    },
    onSuccess: (r) => append([toLine({ ...r.message, products: r.message.products })], r.conversationStatus),
    onError: () => append([{ id: `err-${Date.now()}`, role: "system", text: "Sorry, I could not answer that. Please try again.", products: [] }]),
  });
  const handoff = useMutation({
    mutationFn: async () => {
      const id = chat.data?.id;
      if (!id) throw new Error("The product guide is not available right now.");
      return shop.handoff(id);
    },
    onSuccess: (r) => append([{ id: `handoff-${Date.now()}`, role: "system", text: `Support request ${r.ticketReference} created. Our team will contact you on ${r.contactPhone}.`, products: [] }], r.conversationStatus),
  });
  return { chat: chat.data, isLoading: chat.isLoading, error: chat.error, send, handoff };
}
