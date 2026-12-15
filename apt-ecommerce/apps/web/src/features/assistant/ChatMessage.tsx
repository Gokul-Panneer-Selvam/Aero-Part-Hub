"use client";

import { ArrowUpRight, Package } from "lucide-react";
import { formatPaise } from "@aeroparthub/types";
import type { ChatLine } from "@aeroparthub/data";
import { useUiStore } from "@aeroparthub/store";
import { useNav } from "@/hooks/useNav";

type Props = { message: ChatLine; surface: "floating" | "page" };

/** One chat bubble; recommended products render as links that open the product page. */
export function ChatMessage({ message, surface }: Props) {
  const nav = useNav();
  const setAssistantOpen = useUiStore((s) => s.setAssistantOpen);
  const copy = message.text || (message.streaming ? "Thinking..." : "");

  return (
    <div className={`${surface === "floating" ? "za-chat-bubble" : "za-message"} ${message.role === "user" ? "user" : "assistant"}`}>
      <span className="za-chat-message-copy">{copy}</span>
      {message.products.map((product) => (
        <button
          type="button"
          className="za-chat-product-link"
          key={product.id}
          aria-label={`Open ${product.name} product details`}
          onClick={() => { setAssistantOpen(false); nav.product(product.slug); }}
        >
          <span className="za-chat-product-mark">
            {product.primaryImage?.url ? (
              <img src={product.primaryImage.url} alt={product.primaryImage.alt || product.name} loading="lazy" />
            ) : (
              <Package size={14} />
            )}
          </span>
          <span className="za-chat-product-copy"><strong>{product.name}</strong><small>{formatPaise(product.price.sellingPaise)} · {product.availability.state.replace("_", " ")}</small></span>
          <ArrowUpRight size={14} />
        </button>
      ))}
    </div>
  );
}
