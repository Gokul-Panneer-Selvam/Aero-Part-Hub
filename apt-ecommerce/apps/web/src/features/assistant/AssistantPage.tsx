"use client";

import { useEffect, useRef, useState } from "react";
import { ChevronRight, Cpu, FileText, Layers3, LifeBuoy, LockKeyhole, Search, Send, Sparkles, Truck } from "lucide-react";
import { useAssistantChat } from "@aeroparthub/data";
import { useUiStore } from "@aeroparthub/store";
import { errorMessage } from "@aeroparthub/utils";
import { Heading, PageButton, Status } from "@/components/common/ui";
import { useNav } from "@/hooks/useNav";
import { routes } from "@/lib/routes";
import { ChatMessage } from "./ChatMessage";

export function AssistantPage() {
  const nav = useNav();
  const showToast = useUiStore((s) => s.showToast);
  const { chat, send, handoff } = useAssistantChat();
  const messages = chat?.lines ?? [];
  const [draft, setDraft] = useState("");
  const listRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight;
  }, [messages]);

  return (
    <>
      <Heading title="Meet your build-sidekick" subtitle="Ask about compatibility, specs, parts, or what belongs in your next build." />
      <div className="za-chat-layout">
        <section className="za-card za-chat-window">
          <div className="za-card-head">
            <div className="za-chat-title"><span className="za-chat-avatar"><Sparkles size={16} /></span><span><h2>Zep · AeroPartHub product guide</h2><small>Knows the live product catalogue</small></span></div>
            <Status>Available</Status>
          </div>
          <div className="za-chat-messages" ref={listRef} role="log" aria-live="polite">
            {messages.map((message) => <ChatMessage key={message.id} message={message} surface="page" />)}
          </div>
          <form className="za-chat-input" onSubmit={(event) => { event.preventDefault(); if (!send.isPending && draft.trim()) { send.mutate(draft.trim()); setDraft(""); } }}>
            <input value={draft} onChange={(event) => setDraft(event.target.value)} placeholder="Ask about a build or product spec..." />
            <button className="za-icon-button" type="submit" disabled={send.isPending} aria-label="Send message"><Send size={16} /></button>
          </form>
        </section>
        <aside>
          <section className="za-card">
            <div className="za-card-head"><h2>Useful shortcuts</h2></div>
            <div className="za-card-body za-quick-links">
              <button onClick={() => nav.explore()}><Search size={14} /> Search product specs</button>
              <button onClick={() => nav.go(routes.quotes)}><FileText size={14} /> Ask for a custom build</button>
              <button onClick={() => nav.go(routes.orders)}><Truck size={14} /> Track an order</button>
            </div>
          </section>
          <div className="za-notice" style={{ marginTop: 12 }}><LockKeyhole size={14} /><span>If your question needs a person, hand it off to Support. Your chat will be linked to a ticket reference.</span></div>
          <PageButton primary onClick={() => handoff.mutate(undefined, { onSuccess: (r) => showToast(`Support request ${r.ticketReference} created.`), onError: (e) => showToast(errorMessage(e)) })} icon={<LifeBuoy size={14} />}>Talk to Support</PageButton>
        </aside>
      </div>
    </>
  );
}
