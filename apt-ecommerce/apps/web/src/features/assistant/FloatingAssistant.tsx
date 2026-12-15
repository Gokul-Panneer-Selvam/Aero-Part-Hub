"use client";

import { useEffect, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import { Maximize2, Minimize2, Send, Sparkles, X } from "lucide-react";
import { useAssistantChat } from "@aeroparthub/data";
import { useUiStore } from "@aeroparthub/store";
import { ChatMessage } from "./ChatMessage";

export function FloatingAssistant() {
  const pathname = usePathname();
  const open = useUiStore((s) => s.assistantOpen);
  const expanded = useUiStore((s) => s.assistantExpanded);
  const setOpen = useUiStore((s) => s.setAssistantOpen);
  const setExpanded = useUiStore((s) => s.setAssistantExpanded);
  const { chat, send } = useAssistantChat();
  const messages = chat?.lines ?? [];
  const [draft, setDraft] = useState("");
  const listRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!expanded) return;
    const close = (event: KeyboardEvent) => { if (event.key === "Escape") setExpanded(false); };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [expanded, setExpanded]);

  useEffect(() => {
    if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight;
  }, [messages, open, expanded]);

  const greeting = pathname.startsWith("/products");

  return (
    <div className={`za-floating-assistant${expanded ? " expanded" : ""}`}>
      {open ? (
        <section className="za-floating-chat" role={expanded ? "dialog" : "complementary"} aria-label="AeroPartHub product assistant" aria-modal={expanded || undefined}>
          <div className="za-floating-chat-head">
            <span className="za-assistant-avatar"><Sparkles size={17} /></span>
            <div><strong>AeroPartHub product guide</strong><small>Usually replies right away</small></div>
            <div className="za-floating-chat-head-actions">
              <button type="button" aria-label={expanded ? "Minimize product guide" : "Expand product guide"} title={expanded ? "Minimize chat" : "Open full-height chat"} onClick={() => setExpanded(!expanded)}>
                {expanded ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
              </button>
              <button type="button" aria-label="Close product guide" onClick={() => setOpen(false)}><X size={16} /></button>
            </div>
          </div>
          <div className="za-floating-chat-messages" ref={listRef} role="log" aria-live="polite">
            {messages.slice(-8).map((message) => <ChatMessage key={message.id} message={message} surface="floating" />)}
          </div>
          <form className="za-floating-chat-form" onSubmit={(event) => { event.preventDefault(); if (!send.isPending && draft.trim()) { send.mutate(draft.trim()); setDraft(""); } }}>
            <input value={draft} onChange={(event) => setDraft(event.target.value)} placeholder="Ask about a product or part..." aria-label="Message the product guide" />
            <button type="submit" disabled={send.isPending} aria-label="Send message"><Send size={15} /></button>
          </form>
        </section>
      ) : (
        <div className="za-assistant-collapsed">
          {greeting && <div className="za-assistant-greeting">Hi! How can I help you today?</div>}
          <button className="za-assistant-launch" aria-label="Open product guide" onClick={() => setOpen(true)}><Sparkles size={22} /><i /></button>
        </div>
      )}
    </div>
  );
}
